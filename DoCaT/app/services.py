"""Reglas de negocio. Las búsquedas privadas siempre incluyen al dueño."""
import secrets
import sqlite3
from urllib.parse import quote
from uuid import uuid4

from fastapi import HTTPException

from .database import connect
from .schemas import PetData, PublicPet
from .security import digest

PET_QUERY = """SELECT p.*, t.public_id AS tag_uuid FROM pets p
LEFT JOIN tags t ON t.pet_id=p.id AND t.state='active' """


def owned_pet(db, owner_id, pet_id):
    row = db.execute(PET_QUERY + "WHERE p.id=? AND p.owner_id=?",
                     (str(pet_id), owner_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Mascota no encontrada")
    return private_data(row)


def data_fields(row):
    return {key: row[key] for key in PetData.model_fields}


def private_data(row):
    return {"id": row["id"], "tag_uuid": row["tag_uuid"], **data_fields(row)}


def create_pet(database, owner_id, body):
    fields = body.model_dump(exclude={"public_consent"})
    pet_id = str(uuid4())
    with connect(database, write=True) as db:
        keys = ",".join(fields)
        placeholders = ",".join("?" for _ in fields)
        db.execute(f"INSERT INTO pets (id,owner_id,{keys}) VALUES (?,?,{placeholders})",
                   (pet_id, owner_id, *fields.values()))
        return owned_pet(db, owner_id, pet_id)


def update_pet(database, owner_id, pet_id, changes):
    with connect(database, write=True) as db:
        current = owned_pet(db, owner_id, pet_id)
        merged = data_fields(current) | changes.model_dump(exclude_unset=True)
        # Comprobar contactos después de combinar cambios y valores anteriores.
        valid = PetData.model_validate(merged).model_dump()
        assignments = ",".join(f"{key}=?" for key in valid)
        db.execute(f"UPDATE pets SET {assignments} WHERE id=? AND owner_id=?",
                   (*valid.values(), str(pet_id), owner_id))
        return owned_pet(db, owner_id, pet_id)


def delete_pet(database, owner_id, pet_id):
    with connect(database, write=True) as db:
        owned_pet(db, owner_id, pet_id)
        # Mantener la chapita como revocada: no volver a ponerla en venta/activación.
        db.execute("UPDATE tags SET state='revoked',pet_id=NULL,activation_hash=NULL WHERE pet_id=?",
                   (str(pet_id),))
        db.execute("DELETE FROM pets WHERE id=? AND owner_id=?", (str(pet_id), owner_id))


def activate_tag(database, owner_id, public_id, body):
    with connect(database, write=True) as db:
        owned_pet(db, owner_id, body.pet_id)
        tag = db.execute("SELECT * FROM tags WHERE public_id=?", (str(public_id),)).fetchone()
        if tag is None:
            raise HTTPException(404, "Chapita no encontrada")
        if tag["state"] != "new":
            raise HTTPException(409, "La chapita ya fue utilizada o dada de baja")
        if not secrets.compare_digest(tag["activation_hash"], digest(body.code)):
            raise HTTPException(400, "No se pudo activar la chapita con esos datos")
        try:
            db.execute("""UPDATE tags SET state='active', activation_hash=NULL,
                       pet_id=?, claimed_by=? WHERE public_id=? AND state='new'""",
                       (str(body.pet_id), owner_id, str(public_id)))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "La mascota ya tiene una chapita activa") from None
        return owned_pet(db, owner_id, body.pet_id)


def contact_links(pet):
    message = quote(f"Hi, I found {pet['name']}. I'm contacting you through their DoCaT tag.", safe="")
    def whatsapp(phone):
        return f"https://wa.me/{phone[1:]}?text={message}"
    alternate = pet["alternate_phone"]
    return {
        "call": f"tel:{pet['phone']}", "whatsapp": whatsapp(pet["phone"]),
        "alternate_call": f"tel:{alternate}" if alternate else None,
        "alternate_whatsapp": whatsapp(alternate) if alternate else None,
    }


def public_profile(database, public_id):
    with connect(database) as db:
        tag = db.execute("SELECT state,pet_id FROM tags WHERE public_id=?", (str(public_id),)).fetchone()
        if tag is None or tag["state"] == "revoked":
            raise HTTPException(404, "Perfil inexistente o inactivo")
        if tag["state"] == "new":
            return {"state": "new", "pet": None}
        row = db.execute("SELECT * FROM pets WHERE id=?", (tag["pet_id"],)).fetchone()
        if row is None:
            raise HTTPException(404, "Perfil inexistente o inactivo")
        fields = data_fields(row)
        pet = PublicPet(**fields, links=contact_links(fields))
        return {"state": "active", "pet": pet.model_dump()}

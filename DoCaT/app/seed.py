"""Aprovisionamiento local, nunca expuesto como endpoint público."""
import argparse
import os
from uuid import UUID, uuid4

from dotenv import load_dotenv

from .config import ROOT, Settings
from .database import connect, initialize
from .schemas import Credentials
from .security import digest, password_matches, passwords

DEMO_TAG = "b8fb8f84-8f9f-4faf-93bb-1e2bccfd8119"
DEMO_PET = "499139d7-9925-4f88-9fc1-4eaf960265fe"


def provision_tag(database, code, public_id=None):
    if not 16 <= len(code) <= 128 or code != code.strip():
        raise ValueError("El código requiere 16 a 128 caracteres sin espacios en los extremos")
    public_id = str(UUID(public_id)) if public_id else str(uuid4())
    if UUID(public_id).version != 4:
        raise ValueError("El identificador debe ser un UUID v4")
    with connect(database, write=True) as db:
        row = db.execute("SELECT * FROM tags WHERE public_id=?", (public_id,)).fetchone()
        if row:
            # Repetir el comando nunca reactiva ni cambia una chapita existente.
            if row["state"] == "new" and row["activation_hash"] != digest(code):
                raise ValueError("La chapita existente tiene otro código; no se sobrescribió")
            return public_id
        db.execute("INSERT INTO tags(public_id,activation_hash,state) VALUES (?,?,'new')",
                   (public_id, digest(code)))
    return public_id


def seed_demo(settings):
    credentials = Credentials(email=os.getenv("DOCAT_DEMO_EMAIL", "dueno@example.com"),
                              password=os.environ["DOCAT_DEMO_PASSWORD"])
    code = os.environ["DOCAT_DEMO_ACTIVATION_CODE"]
    if not 16 <= len(code) <= 128 or code != code.strip():
        raise ValueError("El código requiere 16 a 128 caracteres sin espacios en los extremos")
    # Una transacción para que un conflicto no deje media demo creada.
    with connect(settings.database, write=True) as db:
        user = db.execute("SELECT * FROM users WHERE email=?", (str(credentials.email),)).fetchone()
        if user and not password_matches(user["password_hash"], credentials.password):
            raise ValueError("La cuenta ya existe con otra contraseña; no se sobrescribió")
        tag = db.execute("SELECT * FROM tags WHERE public_id=?", (DEMO_TAG,)).fetchone()
        if tag and tag["state"] == "new" and tag["activation_hash"] != digest(code):
            raise ValueError("La chapita demo tiene otro código; no se sobrescribió")
        if user:
            owner_id = user["id"]
        else:
            owner_id = db.execute("INSERT INTO users(email,password_hash) VALUES (?,?)",
                                  (str(credentials.email), passwords.hash(credentials.password))).lastrowid
        pet = db.execute("SELECT owner_id FROM pets WHERE id=?", (DEMO_PET,)).fetchone()
        if pet and pet["owner_id"] != owner_id:
            raise ValueError("La mascota demo ya pertenece a otra cuenta")
        # No recrear una mascota borrada después de haber consumido la chapita.
        if not pet and (not tag or tag["state"] == "new"):
            db.execute("""INSERT INTO pets(id,owner_id,name,photo,status,medical_notes,
                       behavior_notes,area,contact_name,phone) VALUES (?,?,'Luna','dog',
                       'normal','Fictional details for demonstration.','Approach calmly and let her come to you.',
                       'Sample neighbourhood','Demo contact','+12025550123')""", (DEMO_PET, owner_id))
        if not tag:
            db.execute("INSERT INTO tags(public_id,activation_hash,state) VALUES (?,?,'new')",
                       (DEMO_TAG, digest(code)))
    return DEMO_TAG


def main():
    parser = argparse.ArgumentParser(description="Datos de demo y chapitas de DoCaT")
    parser.add_argument("command", choices=["demo", "tag"])
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    settings = Settings.from_env()
    initialize(settings.database)
    try:
        if args.command == "demo":
            public_id = seed_demo(settings)
        else:
            public_id = provision_tag(settings.database, os.environ["DOCAT_TAG_ACTIVATION_CODE"],
                                      os.getenv("DOCAT_TAG_UUID"))
    except (ValueError, KeyError):
        # No imprimir ValidationError ni entornos que puedan contener contraseñas.
        parser.exit(1, "No se pudieron aprovisionar los datos. Revisá las variables, formatos y credenciales existentes. No se sobrescriben datos.\n")
    print(f"Chapita: {public_id}")
    print(f"Ruta pública: /p/{public_id}")
    print("El código se toma del entorno y no se imprime. Repetir el comando no reinicia la activación.")


if __name__ == "__main__":
    main()

<p align="center">
  <img src="DoCaT/docs/media/readme-banner.svg" alt="DoCaT by Bongustec. One tap closer to home. A digital rescue profile on an NFC pet tag." width="100%">
</p>

# DoCaT

**DoCaT helps someone who finds a lost pet reach its family.** An NFC collar tag points to a mobile rescue profile with an up-to-date contact number, the pet’s missing status and any care notes the owner chooses to share. The finder can call or open WhatsApp from the profile without signing in.

[Quick start](#quick-start) · [Five-minute demo](#five-minute-demo) · [Architecture](#architecture) · [Capstone concepts](#capstone-concepts) · [Project documents](#project-documents)

**Project status:** Working local capstone prototype. Physical NFC testing, public deployment and timing trials are pending.

## The 10x goal

An engraved tag has little space and can carry an old phone number. DoCaT keeps the address on the tag stable while the owner updates the profile online. The finder can act on the current information without copying or typing the number.

The target is to cut the time from reading the tag to opening a ready-to-use contact action to **one tenth of the time** needed with an engraved tag. A trial would compare median times on the same phone using the same fictional pet and contact details. The prototype demonstrates the steps and the 10x figure remains a target.

## What you can do

| As an owner | As a finder |
| --- | --- |
| Create an account, sign in and manage your own pet profiles. | Open the link on a tag without signing in. |
| Connect a tag with a separate, one-time activation code. | See the pet’s missing status, general area and rescue notes if shared. |
| Update the profile and download a rescue sheet as a PDF. | Call or open a prefilled WhatsApp message for the owner or alternative contact. |

The MVP supports one active tag per pet. Removing a pet retires its tag, and retired tags cannot be reassigned. The demo uses fictional contacts and local pet illustrations. Tag sales, manufacturing, GPS tracking, photo uploads and automatic notifications are outside the MVP.

<p align="center">
  <img src="DoCaT/docs/media/docat-home.png" alt="English DoCaT homepage showing the tag illustration and account form" width="92%">
  <br>
  <em>The owner’s entry point, with a separate <a href="DoCaT/docs/media/rescue-profile-mobile.png">mobile rescue profile</a> for the finder.</em>
</p>

## Quick start

You’ll need **Python 3.12 or later**, `pip` and `venv`. From the repository root, run these commands. The first launch downloads dependencies.

```bash
cd DoCaT
bash run.sh
```

| Open | Use it to |
| --- | --- |
| [DoCaT](http://localhost:8000/) | Create an account or sign in. |
| [Swagger UI](http://localhost:8000/docs) | Inspect and try the REST API. |
| [Health check](http://localhost:8000/health) | Confirm that the server is responding. |

Use **Create account** to start with your own test data. For a complete tag activation demo, use the seeded account below. Stop the local server with `Ctrl+C`. The app listens on the computer’s loopback address by default. To try a physical tag with a separate phone, the phone needs an address that can reach the app.

## Five-minute demo

In a second terminal in `DoCaT/`, copy `.env.example` to `.env`. Set `DOCAT_DEMO_PASSWORD` and `DOCAT_DEMO_ACTIVATION_CODE` to different random values of at least 12 and 16 characters respectively. Run the demo command and keep the public tag ID it prints.

```bash
.venv/bin/python -m app.seed demo
```

1. Sign in with the demo email and password from `.env`. **Luna** appears under **Your pets**.
2. Select **Connect a tag**, enter the printed tag ID and supply the private activation code.
3. Open **View public profile** in a private browser window. Check the contact buttons without placing a call or sending a message.
4. Back in the owner account, edit Luna, set her status to **Missing** and save. Reload the public profile to see the alert at the same address.
5. Select **Pet sheet** to download the current rescue details as a PDF.

For the full local setup, endpoint reference and demo controls, see the [developer guide](DoCaT/README.md).

## Architecture

![DoCaT system architecture. The NFC tag opens the finder’s browser. Both browser paths go through FastAPI, which checks sessions, calls the pet and tag services and sends eligible data to ReportLab. SQLite stores accounts, sessions, pets and tags.](DoCaT/docs/architecture.svg)

[Editable Archify diagram source](DoCaT/docs/architecture.json)

- **Public read.** The NFC address opens `GET /p/{public_id}`. FastAPI resolves the tag and renders a Jinja2 page. An active tag shows the latest rescue details, a new tag offers activation, and an unknown or retired tag returns `404`. Phone and WhatsApp links open on the finder’s device.
- **Owner write.** The dashboard uses HTML, CSS and plain JavaScript. Private requests carry an expiring bearer token. FastAPI verifies the session, and the service layer checks ownership before changing a pet or using a code. SQLite applies a uniqueness constraint and a transaction so concurrent requests cannot claim the same tag twice.
- **PDF download.** FastAPI retrieves the current pet details after checking ownership, then passes the permitted fields to ReportLab. The resulting PDF is generated in memory and returned as a download.

FastAPI serves both the website and API from a single Uvicorn process. Pydantic validates the inputs. SQLite persists local data in `DoCaT/data/docat.db` by default. Passwords use Argon2id, and the database stores hashes of session tokens and activation codes. An owner explicitly agrees to share the rescue fields. Account credentials and activation codes stay outside the public profile. Keep local `.env` files, database contents and generated reports out of Git.

## Capstone concepts

| Programme concept | How DoCaT demonstrates it | Where to look |
| --- | --- | --- |
| **HTTP API** | Validated requests, JSON error responses and interactive API docs. | [Routes](DoCaT/app/main.py), [schemas](DoCaT/app/schemas.py) |
| **Database** | Accounts, pets, sessions and tag assignments survive a restart. | [SQLite schema and transactions](DoCaT/app/database.py), [services](DoCaT/app/services.py) |
| **Authentication** | Argon2id password hashes, expiring sessions and ownership checks. | [Security helpers](DoCaT/app/security.py), [protected routes](DoCaT/app/main.py), [ownership checks](DoCaT/app/services.py) |
| **PDF reporting** | An owner downloads a rescue sheet generated from the current profile. | [ReportLab generator](DoCaT/app/reporting.py) |
| **Automated tests** (one swap) | Covers access across accounts, validation, persistence and concurrent tag activation. | [Test suite](DoCaT/tests/), [browser walkthrough](DoCaT/scripts/check_browser.py) |

**Why swap caching for tests?** The prototype reads small profiles directly from SQLite. Ownership and activation checks are central to the product, so automated tests cover those guarantees.

To run the test suite from `DoCaT/` after creating the virtual environment:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

## Project documents

| Document | Contents |
| --- | --- |
| [My 10x Solution — Bonguan Juliana](DoCaT/docs/My%2010x%20Solution%20-%20Bonguan%20Juliana.docx) | English capstone submission overview. |
| [Developer guide](DoCaT/README.md) | Demo setup, API contract, project structure and verification. |
| [Frontend design](DoCaT/DESIGN.md) | Brand palette, interface structure and accessibility choices. |
| [Requirements specification](DoCaT/ERS_DoCaT_Capstone.txt) | Requirements, scope and acceptance criteria in Spanish. |
| [Verification record](DoCaT/VERIFICACION.md) | Local test evidence and known limits in Spanish. |

---

**Bonguan Juliana** · FlyRank Internship, Backend Track · DoCaT by Bongustec

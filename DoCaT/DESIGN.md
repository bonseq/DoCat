# DoCaT frontend

The frontend uses English throughout and keeps the supplied DoCaT identity.
The original logo is stored unchanged at `assets/docat-logo-original.png`.
CSS frames its icon and the tag artwork; no generated replacement logo is used.

## Design direction

Pet identification should feel personal and understandable. The landing page pairs
a familiar, physical tag with a straightforward account form. The dashboard puts
pets and their real status first. A finder's public page puts contact actions ahead
of lengthy care notes, especially on a phone.

The early layout was reviewed against the brief before implementation. An anonymous
metrics dashboard and a generic promotional photo would not explain this product;
the tag carrying the actual logo became the main visual instead. No invented
statistics, testimonials, GPS claims or automatic rescue promises are shown.

## Tokens

| Token | Value | Role |
| --- | --- | --- |
| Forest | `#1B493C` | Sampled from the supplied palette; identity and primary actions |
| Coral | `#FD6D48` | Sampled from the supplied palette; brand accents |
| Mist | `#EDF4EC` | Quiet pet-related surfaces |
| Coral wash | `#FFF0E9` | Tag prompts and missing-pet alerts |
| Paper | `#FFFFFF` | Main canvas and forms |
| Ink | `#213E34` | Reading text |

Nunito Sans provides rounded, readable headings and body text. The variable font
and its OFL license are bundled in `assets/fonts/` and served locally. DejaVu Sans
remains the PDF font, under its existing license.

## Structure

```text
Desktop entry                 Signed-in account
logo           navigation     logo             activate / logout
tag story      account form   pets heading             add pet
tag artwork    login/register  pet profiles with real actions
three real setup steps        tag activation help
```

Primary reading alignment is left. Native dialogs hold the pet editor, activation
form and removal confirmation. Dog and cat images are explicitly demo portraits;
uploading a photo is not presented as an available feature.

## Interaction and accessibility

- Labels, helper text, validation, notifications and public errors are English.
- Account switching, password visibility, disabled submit states and form feedback
  are implemented, rather than decorative controls.
- Native dialogs provide modal focus handling and Escape support.
- A skip link, visible focus indicators, labelled icon buttons and live feedback
  support keyboard and assistive technology use.
- Missing status uses text and colour together. Phone actions stay prominent on mobile.
- Font resources and artwork are local; there are no third-party font requests.
- Reduced motion is respected. No decorative autoplay animation is required.
- User-provided names and notes remain text, not injected HTML.
- No real passwords, tag secrets or user data are included in screenshots.

## Verification

`scripts/check_browser.py` exercises desktop and mobile journeys with a temporary
database, checks translated errors, registration, activation, editing, PDF download,
logout, Escape and removal confirmation, and saves previews to ignored `output/`.
The 78 backend tests continue to check the existing ownership and activation rules.
The API payload names and stored status values are unchanged; English presentation
does not change the backend contract. Swagger's existing technical descriptions
remain in Spanish; the user-facing website, contact message and PDF use English.

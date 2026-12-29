# Setup

## 1. Google OAuth client

Everyone sets up their own Google Cloud project and OAuth client. Never share `credentials.json`: a Personal client only accepts the Google account that created it, and any other account gets `client_user_mismatch`.

1. Sign in to the Google account whose mail you want to manage and open <https://console.cloud.google.com/auth/overview/personal>. [Personal mode](https://support.google.com/cloud/answer/15549945) needs no app verification and has no test-user list or 7-day expiry.
2. Create a client of type "Desktop app", named after the computer (for example `gmail-tools-mac`). Leave the option for use by AI agents off; these scripts call the Gmail API directly. Google creates the project and picks its ID; an existing project cannot be switched to Personal mode.
3. Download the JSON and save it as `credentials.json` in the home folder. Create one client per computer.
4. Select that project and enable the Gmail API: <https://console.cloud.google.com/apis/library/gmail.googleapis.com>. No billing account is needed.

The first download opens a browser and writes `token.json` (read-only `gmail.readonly`). The filters skill uses the same `credentials.json` with its own `token_filters.json`, so it asks once more.

Every agent on the computer (Claude Code, Antigravity and others) uses the same home folder, so set up and sign in once per computer, not once per agent.

**Do not use these instead:**

- The OAuth device flow (sign in on another device with a code): [it does not support Gmail scopes](https://developers.google.com/identity/protocols/oauth2/limited-input-device). On a computer without a browser, sign in on one that has a browser.
- An External project left in "Testing": [its tokens expire after 7 days](https://support.google.com/cloud/answer/15549945), so scheduled runs stop working every week.

**Changing to another client or project:** a token keeps working with the client that issued it, so replacing `credentials.json` alone changes nothing. Rename the old `credentials.json`, `token.json` and `token_filters.json`, add the new `credentials.json`, then run each tool once to sign in. Delete the old project only after both work.

## 2. targets.toml

Copy `assets/targets.example.toml` to `<home>/targets.toml`. Each `[[targets]]` entry is one kind of email:

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Unique; used in file names. No spaces or underscores. |
| `from` | yes | Sender address. |
| `subject` | no | Only match emails with this phrase in the subject. |
| `password` | no | Password key, or a list tried in order. Omit for PDFs without a password. |

To stop collecting a sender, comment its entry out instead of deleting it, so its old files stay explained.

## 3. .env

Copy `assets/env.example` to `<home>/.env`. Key `CARD` reads `PDF_PASSWORD_CARD`, so several targets can share a password.

| Variable | Meaning |
|---|---|
| `PDF_PASSWORD_<KEY>` | Password for targets using that key. |
| `EXPORT_PATH` | Optional. Also copy decrypted PDFs to `<EXPORT_PATH>/YYYY-MM`. |

## 4. manifest.csv columns

| Column | Written by | Contents |
|---|---|---|
| `file`, `month`, `target` | both | Saved name, data month, target |
| `received_at`, `message_id`, `sender`, `subject`, `attachment` | download | Source email and original attachment name |
| `size`, `sha256`, `downloaded_at` | download | Downloaded file |
| `encrypted` | decrypt | `yes` if the original needed a password |
| `decrypted_sha256`, `decrypted_at` | decrypt | Decrypted copy |
| `exported_to` | decrypt | Exported copy, if any |

With an export path, decrypt also writes `targets.csv` there: one row per target, `name,status`, where status is `active` or `retired` (an entry commented out of `targets.toml`). Indexes read it instead of `targets.toml`.

## 5. Running from more than one computer

Each computer has its own `<home>/data/manifest.csv`. With an export path, `decrypt_pdfs.py` copies that local file over `<EXPORT_PATH>/manifest.csv` without merging, so a computer with an older manifest erases the rows another one added.

Before a run on a computer that was not the last one used:

1. Wait until the synced export folder is up to date.
2. Compare the two manifests. If the local one has rows the exported one lacks, stop and ask the user; they need merging first.
3. Otherwise copy `<EXPORT_PATH>/manifest.csv` over `<home>/data/manifest.csv`, then run the month as usual.

## Security

- The home folder holds plain-text passwords and a token that reads the whole mailbox. Keep it out of synced or shared folders; revoke the token in your Google account if it leaks.
- `manifest.csv` lists senders and subjects of financial mail; treat it like the PDFs.

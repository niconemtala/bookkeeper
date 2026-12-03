# Setting up the real run

The GitHub Actions workflow (`.github/workflows/run.yml`) reads from Google Drive, files into OneDrive or SharePoint, and keeps the index in OneDrive between runs. It uses `archivist.production.json`.

## 1. Microsoft: an app that can write to the document library

1. In the Microsoft Entra admin centre, go to App registrations and create a new registration. Single tenant is fine. No redirect URI.
2. Under API permissions, add Microsoft Graph application permission `Sites.Selected`, then grant admin consent. To keep it simple instead, use `Files.ReadWrite.All`, which reaches every drive in the tenant.
3. With `Sites.Selected`, grant the app write access to the one SharePoint site (`POST /sites/{site-id}/permissions` with role `write`).
4. Under Certificates & secrets, create a client secret.
5. Find the drive ID: `GET https://graph.microsoft.com/v1.0/sites/{site-id}/drives` and take the document library's `id`.

Secrets: `MS_TENANT_ID`, `MS_CLIENT_ID`, `MS_CLIENT_SECRET`, `MS_DRIVE_ID`.

## 2. Google: read access to the Drive inbox

1. In Google Cloud, create a project, enable the Drive API, and create a service account. Create a JSON key for it.
2. In Drive, share the `Email PDFs` folder with the service account's email address as a Viewer.
3. The folder ID is the last part of the folder's URL.

Secrets: `GOOGLE_SERVICE_ACCOUNT_JSON` (the whole key file), `DRIVE_INBOX_FOLDER_ID`.

## 3. The model

Secret: `ANTHROPIC_API_KEY`, or `OPENROUTER_API_KEY` to run through OpenRouter.

## 4. GitHub

Add the secrets above under Settings → Secrets and variables → Actions. Then set the Apps Script's `GITHUB_REPO` and `GITHUB_TOKEN` script properties (see `apps_script/Code.gs`) so new PDFs start a run straight away. Without them, the daily 07:15 UTC run still picks everything up.

## 5. First run

Run the workflow by hand from the Actions tab. The first run finds no index in OneDrive and starts one. Check the run report (uploaded as an artifact), then let the schedule take over.

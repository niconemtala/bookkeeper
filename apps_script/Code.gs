/**
 * Email attachments -> Google Drive, then tell GitHub to run the archivist.
 *
 * v1 saved PDFs only. This saves every attachment that could be a business document
 * (PDFs, photos, Word, Excel, PowerPoint, and anything unfamiliar) into Drive under
 * "Email PDFs/YYYY-MM/", and labels the thread so it is not saved twice. The archivist
 * reads what it can and parks the rest for a person, so nothing is silently dropped.
 * Only obvious noise is skipped: inline images (signature logos), calendar invites,
 * contact cards and signature files.
 *
 * Some receipts have no attachment at all: the email is the receipt (taxi rides, online
 * orders, app stores). Those are saved as .eml files, so the archivist can read them too.
 * New in v2: when anything was saved, it sends a repository_dispatch to GitHub, which
 * starts the filing run straight away instead of waiting for the daily schedule.
 *
 * Setup (once):
 *   1. Paste this into a new Apps Script project (script.google.com) on the inbox's account.
 *   2. Project Settings -> Script Properties:
 *        GITHUB_REPO   owner/archivist
 *        GITHUB_TOKEN  a fine-grained token for that one repo, with "Contents: read and write"
 *                      (repository_dispatch needs it). Leave both out to only save the files.
 *   3. Run installTrigger() once and accept the permissions.
 */

const ROOT_FOLDER = 'Email PDFs'; // v1's folder name, kept so nothing moves; it now holds all formats
const DONE_LABEL = 'PDF-Filed';
const SEARCH = 'has:attachment -label:' + DONE_LABEL + ' newer_than:30d';
const SKIP_EXT = /\.(ics|vcf|p7s|asc|sig)$/i;
const SMALL_IMAGE = 15 * 1024; // images under this size are almost always logos and icons
// Emails that are themselves receipts. Marketing that slips in is read, called "other" and skipped.
const RECEIPT_SEARCH = '-has:attachment -label:' + DONE_LABEL + ' newer_than:30d ' +
    'subject:(receipt OR invoice OR "order confirmed" OR "order confirmation" OR "your order" OR ' +
    '"payment received" OR "your trip" OR "your ride" OR "thanks for your payment")';

function savePdfs() {
  const label = GmailApp.getUserLabelByName(DONE_LABEL) || GmailApp.createLabel(DONE_LABEL);
  const root = folderNamed_(DriveApp.getRootFolder(), ROOT_FOLDER);
  let saved = 0;

  GmailApp.search(SEARCH, 0, 50).forEach(function (thread) {
    thread.getMessages().forEach(function (msg) {
      const month = Utilities.formatDate(msg.getDate(), Session.getScriptTimeZone(), 'yyyy-MM');
      const folder = folderNamed_(root, month);
      msg.getAttachments({ includeInlineImages: false }).forEach(function (att) {
        if (!wanted_(att)) return;
        // The archivist dedupes by content, so a repeated name is harmless; keep it readable.
        if (folder.getFilesByName(att.getName()).hasNext() &&
            sameSize_(folder.getFilesByName(att.getName()).next(), att)) return;
        folder.createFile(att.copyBlob()).setDescription('From: ' + msg.getFrom() + ' | ' + msg.getSubject());
        saved++;
      });
    });
    thread.addLabel(label);
  });

  GmailApp.search(RECEIPT_SEARCH, 0, 50).forEach(function (thread) {
    thread.getMessages().forEach(function (msg) {
      const month = Utilities.formatDate(msg.getDate(), Session.getScriptTimeZone(), 'yyyy-MM');
      const folder = folderNamed_(root, month);
      const name = (msg.getSubject() || 'email').replace(/[\\/:*?"<>|]/g, '-').slice(0, 120) + '.eml';
      if (folder.getFilesByName(name).hasNext()) return;
      folder.createFile(Utilities.newBlob(msg.getRawContent(), 'message/rfc822', name))
          .setDescription('From: ' + msg.getFrom() + ' | receipt in the email body');
      saved++;
    });
    thread.addLabel(label);
  });

  if (saved > 0) dispatch_(saved);
  console.log('Saved ' + saved + ' file(s)');
}

function wanted_(att) {
  const name = att.getName() || '';
  const type = att.getContentType() || '';
  if (SKIP_EXT.test(name) || type === 'text/calendar' || type === 'text/x-vcard') return false;
  if (type.indexOf('image/') === 0 && att.getSize() < SMALL_IMAGE) return false;
  return true;
}

function dispatch_(count) {
  const props = PropertiesService.getScriptProperties();
  const repo = props.getProperty('GITHUB_REPO');
  const token = props.getProperty('GITHUB_TOKEN');
  if (!repo || !token) return;
  const res = UrlFetchApp.fetch('https://api.github.com/repos/' + repo + '/dispatches', {
    method: 'post',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json' },
    payload: JSON.stringify({ event_type: 'new-pdfs', client_payload: { count: count } }),
    muteHttpExceptions: true,
  });
  if (res.getResponseCode() !== 204) {
    // Not fatal: the daily scheduled run will pick the files up anyway.
    console.warn('GitHub dispatch failed: ' + res.getResponseCode() + ' ' + res.getContentText());
  }
}

function folderNamed_(parent, name) {
  const it = parent.getFoldersByName(name);
  return it.hasNext() ? it.next() : parent.createFolder(name);
}

function sameSize_(file, att) {
  return file.getSize() === att.getSize();
}

function installTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'savePdfs'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('savePdfs').timeBased().everyMinutes(10).create();
}

/**
 * Email PDFs -> Google Drive, then tell GitHub to run the archivist.
 *
 * The same job as v1's script: every 10 minutes, save each PDF attachment from new mail
 * into Drive under "Email PDFs/YYYY-MM/" and label the thread so it is not saved twice.
 * New in v2: when anything was saved, it sends a repository_dispatch to GitHub, which
 * starts the filing run straight away instead of waiting for the daily schedule.
 *
 * Setup (once):
 *   1. Paste this into a new Apps Script project (script.google.com) on the inbox's account.
 *   2. Project Settings -> Script Properties:
 *        GITHUB_REPO   owner/archivist
 *        GITHUB_TOKEN  a fine-grained token for that one repo, with "Contents: read and write"
 *                      (repository_dispatch needs it). Leave both out to only save PDFs.
 *   3. Run installTrigger() once and accept the permissions.
 */

const ROOT_FOLDER = 'Email PDFs';
const DONE_LABEL = 'PDF-Filed';
const SEARCH = 'has:attachment filename:pdf -label:' + DONE_LABEL + ' newer_than:30d';

function savePdfs() {
  const label = GmailApp.getUserLabelByName(DONE_LABEL) || GmailApp.createLabel(DONE_LABEL);
  const root = folderNamed_(DriveApp.getRootFolder(), ROOT_FOLDER);
  let saved = 0;

  GmailApp.search(SEARCH, 0, 50).forEach(function (thread) {
    thread.getMessages().forEach(function (msg) {
      const month = Utilities.formatDate(msg.getDate(), Session.getScriptTimeZone(), 'yyyy-MM');
      const folder = folderNamed_(root, month);
      msg.getAttachments({ includeInlineImages: false }).forEach(function (att) {
        const isPdf = att.getContentType() === 'application/pdf' || /\.pdf$/i.test(att.getName());
        if (!isPdf) return;
        // The archivist dedupes by content, so a repeated name is harmless; keep it readable.
        if (folder.getFilesByName(att.getName()).hasNext() &&
            sameSize_(folder.getFilesByName(att.getName()).next(), att)) return;
        folder.createFile(att.copyBlob()).setDescription('From: ' + msg.getFrom() + ' | ' + msg.getSubject());
        saved++;
      });
    });
    thread.addLabel(label);
  });

  if (saved > 0) dispatch_(saved);
  console.log('Saved ' + saved + ' PDF(s)');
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

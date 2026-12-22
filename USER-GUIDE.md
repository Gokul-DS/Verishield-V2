# VeriShield 2.6 • Operator guide

## Start on Windows

Use synthetic records on a private Windows x64 computer with Python 3.12 and the Python launcher. Back up existing closed vaults before upgrading. New team tables are added on first open. For evaluation, create a new profile.

Choose one installation method.

- Portable ZIP — Extract All into a new folder in your user account. Open the VeriShield folder.
- Optional unsigned Windows installer — Installs the application files under %LOCALAPPDATA%\VeriShield-2.6. It will not overwrite an existing installation. The executable has been cross-compiled but not tested on Windows. Use the ZIP if the executable is blocked. Do not disable Windows protections.

Double-click Start-VeriShield.bat. First use needs internet to install dependencies. Keep the console open. Use Create-Shortcut.bat if you want a desktop shortcut. This is a local browser application and requires Python even after installation.

Choose C to create a profile. Enter the name and a vault passphrase of at least 12 characters, confirm it, then set a separate administrator password. Input is hidden. Use O to open an existing profile. There is no password recovery. Keep the vault passphrase with the owner.

The browser opens a local address with a different port each time. Use the URL printed in the console. The profile name is the administrator username. Other members sign in with their own credentials after the administrator opens the workspace.

## Session timing

The local workspace expires a browser login after 15 minutes without an authenticated request. Typing notes alone does not contact the server. With JavaScript enabled, a warning appears during the last minute. Choose **Continue session** to renew the login without submitting your notes. To save a decision, use the review form separately.

Background status checks do not renew a login. An expired session or a different login in a shared browser can cause an older tab to clear, including an open report. Unsaved notes are lost on expiry. A temporary connection failure hides the page until the server can verify the session again. Choose **Check connection** when the launcher is available. A paused tab still has the underlying data in memory.

Sign out before handing over the workstation. The monitor checks periodically, and background browser timers may be delayed. It cannot lock the operating system, revoke downloaded files, or close an unlocked desktop profile. Close your tabs and stop the launcher to close the profile.

## Assign work

In Team and retention, the administrator can add a member, change their role, disable them or restore access. Give the initial password privately. The member should change it in Settings. Changing a role or disabling a member ends their active sessions on the next request. Changing a browser password does not rotate the vault passphrase.

| Capability | Operator | Reviewer | Administrator |
| --- | --- | --- | --- |
| Read all shared scans, evidence, history and results | Yes | Yes | Yes |
| Submit a scan | Yes | No | Yes |
| Record a decision, open a printable report or export PDF | No | Yes | Yes |
| Manage accounts, inspect audit log, delete records | No | No | Yes |

Use separate browser profiles or sign out between users on one workstation. Different tabs in one browser profile share a login. The app processes one request at a time. Do not expose it on a network. Separate vaults are needed if two groups must not see each other's documents. The app cannot prevent copies of information visible on screen.

## Work through the review queue

Open Review queue in the sidebar or use the pending and manual counts on the dashboard. All members can inspect evidence. Reviewers and administrators can save decisions. The queue omits applicant names, document numbers and notes. Opening evidence displays the full record.

The queue lists 12 cases per page, oldest first. Select a count to filter or reverse the order to see new arrivals. The 24-hour view counts time since screening, including time before a case was reopened. It overlaps the two open statuses. It is a workload reminder and carries no risk or compliance judgment.

Open a case from the queue to use **Back to queue** or **Save and open next**. Both carry the owner, status and sort controls. The first button returns without saving. The second saves only this case, then finds the next available case in order. It skips other owners, crosses page boundaries and returns to the list at the end. It never wraps to the start or claims the next case. Check the saved case number in the notification before working on the next record.

**Save Review Determination** stays on the current case. After saving a decision, open Review queue again to refresh the list. Reviewed and Cleared After Review move out of the queue and remain in History. Pending Review and Requires Manual Verification stay open. Opening a case does not reserve it. Use **Claim case** before starting a long review.

## Distribute work as an administrator

1. Open **Team and retention**. The Open reviews table lists unassigned work, your own cases and each enabled reviewer, including people with zero claims. Manual and 24-hour counts can overlap. The oldest timestamp is the original screening time in UTC.
2. Choose **Browse unassigned** and inspect the evidence. Choose a reviewer under **Assign to a reviewer**, then select **Assign case**. The selector is available when the case is open and unassigned and at least one enabled reviewer exists.
3. Ask the reviewer to refresh **My cases** in their own session. The desk has no push notifications. The reviewer can release the case or save a decision.
4. To change the owner, explicitly release the claim before choosing a different reviewer. The audit log records who assigned or released the case. Reviewers cannot assign cases to colleagues.

## Coordinate a shared queue

The ownership filters work together with the status and age counts. **Everyone** includes all open cases. **Unassigned** shows available work. **My cases** shows your claims. **Claimed** shows all reserved cases. The age filter includes pending and manual work at least 24 hours old.

Reviewers and administrators may claim an unassigned case or save an unassigned decision directly. A claim remains in the local profile after logout or restart. There is no automatic timeout. Pending and manual decisions keep the claim. Reviewed and cleared decisions release it. Reopened cases return unassigned.

Only the current owner can save a claimed decision. Administrators can explicitly release another member's claim. Disabling a member or changing them to an operator releases their cases. Ownership changes are logged and invalidate older copies of the decision form. Refresh before editing. Claiming or releasing reloads the page. Save important work first.

Claims coordinate decisions within a shared profile. They do not hide records from teammates. All members can still see the same underlying evidence. Keep separate profiles for groups that require isolation.

Before upgrading, back up the closed profile. First open creates an assignment table. Existing screenings start unassigned. No manual data conversion is needed.

## Run a practice review

1. Select New screening, choose samples/expired.png and leave optional claims empty. The test page is incomplete. Expect manual review, an expired date and no overall score.
2. Select a text reading to see its source. Check the printed dates and names. Recognition confidence does not prove authenticity. A warning is a reason to inspect the source.
3. Sign in as a reviewer. Open the case from History. Record a decision and factual notes, then save. Download a PDF only if needed. Downloads are outside the encrypted workspace.
4. Try samples/blank.png. The app should reject it without creating a record.
5. To hand off the workstation, sign out. For a full lock, close all tabs and press Ctrl+C in the console. Closing the browser alone leaves the profile open in memory.

## Clean up and uninstall

In **History**, administrators can select **Delete** to preview one case. Check the status, owner and shared document count. Select **Cancel** to keep the case. To remove it, type the full displayed number, including leading zeros, and choose **Delete case**. The preview expires after 10 minutes. A changed review, assignment or shared reference count requires a new confirmation. A case can be deleted while assigned, so coordinate with the owner first.

The single-case form now requires a fresh preview token and exact case number as well as the existing session protection. Older scripts that submit a bare deletion request receive a conflict response.

Team and retention previews reviewed or cleared cases older than 30, 60, 90, 180 or 365 days since upload. The default preview is 90 days. Saving the window alone does not delete data. Check the listed IDs and type DELETE only when ready. A changed preview must be refreshed. Pending cases are excluded. Shared files are retained until the last linked record is removed. Audit entries, previously exported files and backups remain.

Check the console for cleanup warnings. A locked temporary file can require manual cleanup after shutdown. Close the program before removing the installation folder and optional shortcut. Vaults in %USERPROFILE%\.verishield-profiles are separate. Preserve a backup. This release has no automatic uninstaller.

## Check decision history

Reviewers and administrators can open a result and scroll below the review form to see the latest ten saved decisions for that case. Each new entry records the previous and new status, account, UTC time and submission channel. Changes to notes are labelled without copying the text into the log. Earlier entries may show only the destination status. The timeline uses local audit records and does not provide an independent or tamper-proof record.

A saved decision and its audit entry share one database transaction. If an older tab submits a stale decision, VeriShield reloads the current case with a warning. Unsaved text is discarded. Read the latest decision and re-enter any relevant observations before resubmitting. Review notes are limited to 4,000 characters.

### API clients

Read the owner in `data.assigned_to` (null when free). Treat revisions as opaque strings. Read `data.revision` from `GET /api/screening/{id}` and send it as `revision` with an explicit `status` in the JSON body of `POST /api/review/{id}`. On HTTP 409, fetch the case again for human review. Omitting the revision retains compatibility with older clients but cannot detect a stale client copy. Omitting `notes` preserves the current text. An empty string clears it. Invalid payloads return HTTP 400. A failed database save returns HTTP 503.

## Find prior work

Use **History** to search by name, document number or case ID. Enter a leading # for an exact ID, such as #000101. An unprefixed number also searches within names and document numbers. Percent and underscore are literal characters. Start and end dates include the full UTC day. History uses the original screening date.

Administrators can choose **Case events** on a result to see linked audit events, then narrow the list by action or date. The action list comes from the recorded data. Audit dates refer to event times. Deleting a screening detaches its event links, so the case filter cannot reconstruct deleted case histories. The audit log is a local operational record without independent tamper protection.

Search and pagination forms send terms in the request body. Old links with query parameters still work. Avoid putting private text in bookmarked URLs. Search terms remain visible in the form and results while open. A browser may ask to resubmit when refreshing a search. Use **Reset** to return to the full list. Use synthetic examples only.

## Choose an export

Reviewers and administrators can open two previews from a case.

| Preview | Included | Intended use |
| --- | --- | --- |
| View report | Recorded profile, masked number, checks, recommendation, source hash, available reviewer identity and notes | Internal inspection of a synthetic case |
| Case summary | Internal case ID, generation time, mode, review status, recorded assessment and grouped check counts | Internal handoff without copying names or free-text fields |

Both formats are preliminary. A summary can still be linked to the record by case ID. Treat the detailed version as sensitive because notes and findings may contain identifiers, even with the document number masked.

Use **Download PDF** on the preview to export. If the saved case has changed, inspect the refreshed preview before trying again. The direct PDF shortcut on a result or history row generates the current detailed report. The person exporting a report is recorded separately from the saved reviewer. An absent reviewer stays unrecorded.

For text outside the built-in PDF font, the download route opens the HTML preview. Choose **Print or save** and select the browser's PDF option. Check the spelling and rendering of names and notes, especially when a language font is missing. Browser printing is outside the app's control. Downloaded or printed copies are outside the encrypted profile.

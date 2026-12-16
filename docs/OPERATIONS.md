# IOF Seva – Operations guide (backup, retention, security, go-live)

## 1. Architecture
Browser -> Next.js server (`web`, port 3000) -> Odoo 19 (`odoo/otm_iof_seva`, port 8069, **not public**) -> PostgreSQL + filestore.
Only the Next.js server should reach Odoo. Put Odoo behind the firewall / private network; expose only the Next.js site over HTTPS.

## 2. Go-live checklist
1. Odoo: install `otm_iof_seva`, create real users (Settings > Users, or Seva portal > Users). Delete demo users (`*@iof.demo`).
2. Odoo System Parameters: `otm_iof_seva.public_key` = long random string. Same value in web `.env.local` as `IOF_PUBLIC_KEY`.
3. Odoo `odoo.conf`: `list_db = False`, strong `admin_passwd`, `proxy_mode = True` when behind nginx, `workers >= 4` for production.
4. Web `.env.local`: `NEXT_PUBLIC_DATA_SOURCE=odoo`, `ODOO_URL`, `ODOO_DB`. Run `npm ci && npm run build && npm start` under systemd/pm2.
5. HTTPS only (nginx/Caddy). Cookies are `secure` in production automatically.
6. Import the Excel register: IOF Seva > Configuration > Import Excel Register. Check the warnings list.
7. Run module tests: `odoo-bin -d <db> -u otm_iof_seva --test-tags /otm_iof_seva --stop-after-init`.

## 3. Backup (victim data is sensitive: back up daily, test restore monthly)
Daily (cron, 02:00):
```
pg_dump -Fc -U odoo <db> > /backup/iof-$(date +%F).dump
tar czf /backup/iof-filestore-$(date +%F).tgz ~odoo/.local/share/Odoo/filestore/<db>
find /backup -name 'iof-*' -mtime +30 -delete        # keep 30 days
```
Copy backups off the server (encrypted, e.g. `age`/`gpg`, to a different region/provider). Restore test:
`createdb restore_test && pg_restore -d restore_test iof-DATE.dump`, restore filestore, start Odoo on a spare port, open a case with a document.

## 4. Retention policy (proposal – IOF to approve)
| Data | Keep | Then |
|---|---|---|
| Open cases | until closed | – |
| Closed cases + timeline + finance | 7 years | anonymise victim name/contact/passport, keep statistics |
| Documents (passport, medical) | 2 years after closure | delete attachment |
| Public-form reports never converted | 1 year | delete |
| Backups | 30 days rolling + 1 monthly for 12 months | delete |
Deletion/anonymisation should be run by a President-approved scheduled action; cases are never hard-deleted in the UI (audit trail is immutable).

## 5. Security notes
- Authorisation is enforced by Odoo (groups + record rules); the Next.js UI only hides things. Never expose Odoo directly.
- Next.js adds CSP, X-Frame-Options, nosniff, HSTS, Referrer-Policy; login is limited to 8 attempts / 15 min per IP+e-mail; API calls check Origin; request size capped at 20 MB.
- Public report form: honeypot, min fill time, 5/h per IP, 300/day, shared-secret between Next.js and Odoo.
- Timeline events are immutable; closed cases are locked; only the President can reopen.
- Rotate `IOF_PUBLIC_KEY` and Odoo `admin_passwd` yearly; disable users who leave (Users page) – never delete.
- Rate limiter is per Next.js process; for several instances put the limit in nginx (`limit_req`) as well.

## 6. Monitoring
- Odoo log: errors "public report failed", cron "escalate unassigned cases" (daily).
- Uptime check on `/login` (web) and `/iof/site` (through web: `/api/site`).

## Notifications (Phase 7)
- Events (new case, assigned, critical, transfer request / transferred in / decided, status change, overdue) are configured by the President in portal **Settings → Alert events** (or Odoo: IOF Seva → Configuration → Notifications). Each user sets their own e-mail / WhatsApp in **Settings → My alerts**.
- Messages contain only case no., issue type and committee + a link. Never victim or passport data.
- **E-mail**: configure an outgoing mail server in Odoo; mails go through the standard mail queue.
- **WhatsApp**: Odoo POSTs `{"to","text","event","caseId"}` (Bearer token) to a gateway/middleware URL. Set system parameters `otm_iof_seva.whatsapp_url`, `otm_iof_seva.whatsapp_token`. Queue = IOF Seva → Configuration → WhatsApp Outbox (3 retries, sent rows purged after 30 days). Meta Cloud API needs approved templates: let the middleware map the text to a template.
- `otm_iof_seva.portal_url` (e.g. https://seva.example.org) adds a case link to messages.

## Merged public site (Phase 8)
The public website (volunteer registration, support tickets, CMS, visual editor) comes from the separate "iof-seva1" build; see `docs/DEPLOYMENT_SITE.md` and `docs/VOLUNTEER_API.md`. The old simple Website CMS and `/report` form of the portal were removed; `/support` replaces `/report`. Required system parameter: none new; `otm_iof_seva.public_key` is no longer used.

## Passwords
- Every user can change their own password in **Settings → Change password** (10+ chars, upper, lower, number). They are signed out afterwards.
- Forgotten password: the President resets it in **Coordinators / Users → Edit → New password** (same policy).

## Deploying an update
`sudo /opt/iof-seva/scripts/deploy-server.sh [-i new_modules] [-m updated_modules]`
When Odoo modules change the script stops the `elysians` service, updates the modules, starts it again, then builds and restarts the web app.

## Weekly report
Every week Secretary/President and Province Heads (with e-mail alerts on) receive an Excel file: cases by province and status, plus the list of open cases (no victim details). Each person only gets cases they may see.
- Turn off: Settings → Technical → System Parameters → `otm_iof_seva.weekly_report` = `0`
- Change day/time: Settings → Technical → Scheduled Actions → "IOF Seva: weekly case report"
- Send a test now: open the scheduled action and click **Run Manually**. Needs an outgoing mail server.

## Retention
Closed cases are only ever **archived** (never deleted). Set `otm_iof_seva.retention_months` (System Parameters) to e.g. `24`: the weekly job "IOF Seva: archive old closed cases" then hides closed cases older than that. `0` (default) = off. Restore: Odoo back-end → Cases → Filters → Archived → Unarchive. Agree the period with IOF first.

## Backups
`scripts/backup-server.sh` dumps the database and the filestore (case documents) every night at 02:30 into `/var/backups/iof-seva`, keeping 14 days (install lines are at the top of the script). Copy that folder off the server regularly.
Restore: `sudo -u postgres createdb demo_restore && sudo -u postgres pg_restore -d demo_restore <file>.dump`, then unpack the `.tgz` into the Odoo `filestore` folder under the new database name.

## Mobile app (PWA)
The portal installs on phones as an app (no app store): open `https://<your-domain>/login` in Chrome (Android) → menu → **Install app**; on iPhone use Safari → Share → **Add to Home Screen**. It opens full-screen with the IOF icon. The service worker caches only icons/static files and an offline page; **case data is never stored on the phone**. Needs HTTPS. Case lists use a compact card layout on small screens.

## Follow-ups and quick status
- Case page → **Follow-up**: log what happened and set the **next follow-up date** (or pick Tomorrow / 3 days / 1 week / 2 weeks). On that day the handler gets a to-do in the bell and an e-mail ("Case follow-up is due"; switch on/off in Settings → Alert events). If nobody handles the case yet, the regional heads are reminded. The daily job is "IOF Seva: case follow-up reminders".
- **Next step** buttons under the case header move a case along the approved process in one click (Start work, Waiting sponsor/judiciary, Mark completed, Close case). Update status only lists statuses the process allows.

### Dashboard follow-ups card
The dashboard shows a **Follow-ups** card (overdue in red, today in amber, next 7 days) for every role, limited to cases the user can see (handlers see only their own). Deploy: `sudo ./scripts/deploy-server.sh -m otm_iof_seva`.

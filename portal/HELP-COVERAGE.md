# Help coverage

Written by `node tools/help-check.mjs --write` (in `portal/frontend`). Do not edit by hand.

One row for every option, column and status. "yes" means the text exists in that language; the check fails when one is missing.

| | English | Hindi | Gujarati |
|---|---|---|---|
| topics | 52 | 52 | 52 |
| options | 367 | 367 | 367 |
| columns | 369 | 369 | 369 |
| mistakes | 164 | 164 | 164 |
| questions | 40 | 40 | 40 |
| terms | 60 | 60 | 60 |
| demos | 48 | 48 | 48 |

Screenshots: 0 real, 47 pending. Labels proven in the code: 1526.

## start

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| start | sign-in (#/help/sign-in) | option: User name | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | option: Password | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | option: Sign in | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | option: Forgot password | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | option: Send me a temporary password | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | option: Back to sign in | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | option: Verify | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | option: Stay signed in + Sign out now | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | column / status: idle_timeout_min | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | column / status: session_max_hours | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | column / status: pw_min_length | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | column / status: pw_history | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | column / status: pw_max_age_days | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | sign-in (#/help/sign-in) | column / status: lockout_attempts + lockout_minutes | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py, app/domain.py, frontend/src/js/main.js |
| start | my-account (#/help/my-account) | option: Change password | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py |
| start | my-account (#/help/my-account) | option: Turn on two-factor | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py |
| start | my-account (#/help/my-account) | option: Turn off two-factor | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py |
| start | my-account (#/help/my-account) | option: Sign out other sessions | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py |
| start | my-account (#/help/my-account) | option: Close | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py |
| start | my-account (#/help/my-account) | column / status: recovery code | yes | yes | yes | yes | pending-spec | frontend/src/js/views/login.js, app/auth.py |
| start | roles (#/help/roles) | option: Calls / Inward / Outward / OEM RMA access | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | option: Asset dashboard / register / reports access | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | option: Maintenance register (repairs) | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | option: Extended access | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | column / status: Administrator | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | column / status: User | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | column / status: User · Extended access | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | column / status: Read-only | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | roles (#/help/roles) | column / status: Team Leader/SI | yes | yes | yes | yes | pending-spec | README.md, frontend/src/js/ui/shell.js, app/auth.py, frontend/src/js/views/admin-users.js, app/edit.py |
| start | workflow (#/help/workflow) | column / status: Automatic work | yes | yes | yes | yes | not needed | README.md, app/importer.py, app/pm.py, app/maint.py, app/amcremoval.py, app/scheduler.py |
| start | screen (#/help/screen) | option: Search assets, calls, parts, RMA, engineers | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | option: Light + Dark + Automatic (follows system) | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | option: Keyboard shortcuts | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | option: My account | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | option: Sign out | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | option: Menu | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | column / status: Live · updated {} | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | column / status: Connecting… + Reconnecting… | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | column / status: Offline | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | column / status: Ctrl + K | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | column / status: Esc | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |
| start | screen (#/help/screen) | column / status: Tab + Space + Enter | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/shell.js, frontend/src/js/ui/search.js |

## registers

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| registers | register-tools (#/help/register-tools) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | register-tools (#/help/register-tools) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | register-tools (#/help/register-tools) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | register-tools (#/help/register-tools) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | register-tools (#/help/register-tools) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | register-tools (#/help/register-tools) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | register-tools (#/help/register-tools) | option: Narrow down results | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: Show fewer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: More | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: New {} | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: Assign engineer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: Old engineer + New engineer + Reason | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: Print barcode labels | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: Record PM for listed assets | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | option: Reset to default + Save + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/views/assign-engineer.js |
| registers | register-tools (#/help/register-tools) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | record (#/help/record) | option: Details + Calls and parts + Software + Documents + History | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Edit | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Save changes | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Rename | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Verify | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Record check | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Record PM | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Label | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Inward + Outward | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Archive | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Restore | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Replace + Redeploy + Remove from AMC + Reinstate in AMC | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Print + Close | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | option: Discard my edits and load the latest | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | record (#/help/record) | column / status: Added in the portal | yes | yes | yes | yes | pending-spec | frontend/src/js/views/record.js, frontend/src/js/views/pm-record.js, app/edit.py |
| registers | reg-assets (#/registers/assets) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-assets (#/registers/assets) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-assets (#/registers/assets) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-assets (#/registers/assets) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-assets (#/registers/assets) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-assets (#/registers/assets) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-assets (#/registers/assets) | option: Record | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | option: Class + Type + Status + Cover + Engineer + Make + OS family + Location | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | option: PM this quarter | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | option: Physical check | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | option: User in HR master | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | option: Data quality | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | option: Asset (CI) + Class + Type + Hostname + Description | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: Make + Model + Serial + ONGC asset ID + ONGC census no. + OS family + Operating system + Firmware + IP address + Management IP + Installed on | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: Sub type + Processor + RAM + Storage + Attached monitor model + Attached monitor serial + Ports + Network ports available + Capacity + Battery quantity + Battery spec | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: User CPF no. | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: Floor / area + Room | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: Cover type + Cover ends + Rate component + Rate value | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: Purchased on + Purchase cost + Vendor + Purchase order no. + Refresh due on | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: PM done on + PM done by + PM signed by | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | option: Remarks | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-assets (#/registers/assets) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-assets (#/registers/assets) | column / status: Asset (CI) | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Class + Type | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Make / model | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Serial | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: User | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Location | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Engineer | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Cover + Cover ends | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: PM | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Rate component + Rate value | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Last verified | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-assets (#/registers/assets) | column / status: Deployed | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-assets (#/registers/assets) | column / status: In stock + Standby | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-assets (#/registers/assets) | column / status: Offline | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-assets (#/registers/assets) | column / status: Out of AMC | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-assets (#/registers/assets) | column / status: Surplus + Not in use + Transferred | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-assets (#/registers/assets) | column / status: Active | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-assets (#/registers/assets) | column / status: Renewal due | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-assets (#/registers/assets) | column / status: Lapsed | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-calls (#/registers/calls) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-calls (#/registers/calls) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-calls (#/registers/calls) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-calls (#/registers/calls) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-calls (#/registers/calls) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-calls (#/registers/calls) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-calls (#/registers/calls) | option: Status + Priority + Engineer + Spare + Asset class | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | option: Age of open calls | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | option: Month logged | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | option: Data quality | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | option: SR ID + ONGC ticket no. + Logged by ONGC + Logged by CIPL | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-calls (#/registers/calls) | option: User CPF no. + Zone + Site + Site in-charge + Problem | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-calls (#/registers/calls) | option: Closed on | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-calls (#/registers/calls) | option: Spare required + Part no. required + Spare note + Faulty spare sent on + OEM RMA no. | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-calls (#/registers/calls) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-calls (#/registers/calls) | column / status: SR ID | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | column / status: Logged | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | column / status: Asset (CI) | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | column / status: User | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | column / status: Problem | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | column / status: Engineer | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | column / status: Age / TAT (d) | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-calls (#/registers/calls) | column / status: Raised | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-calls (#/registers/calls) | column / status: Resolved | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-calls (#/registers/calls) | column / status: P1 + P2 + P3 | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-calls (#/registers/calls) | column / status: Awaiting part | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-calls (#/registers/calls) | column / status: No part required | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-inward (#/registers/inward) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-inward (#/registers/inward) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-inward (#/registers/inward) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-inward (#/registers/inward) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-inward (#/registers/inward) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-inward (#/registers/inward) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-inward (#/registers/inward) | option: Receipt | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | option: Month + Received by + Location + Data quality | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | option: Inward date + SR ID + Asset (CI) + Part + Part no. | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-inward (#/registers/inward) | option: Bill no. + Courier AWB + Received on + Remarks | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-inward (#/registers/inward) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-inward (#/registers/inward) | column / status: ID | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | column / status: Date | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | column / status: SR ID | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | column / status: Asset (CI) | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | column / status: Part | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | column / status: Bill + AWB | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | column / status: Received by + Received | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-inward (#/registers/inward) | column / status: Transit (d) | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-outward (#/registers/outward) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-outward (#/registers/outward) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-outward (#/registers/outward) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-outward (#/registers/outward) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-outward (#/registers/outward) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-outward (#/registers/outward) | option: Gate pass + Dispatch | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | option: Sent to + Month + Data quality | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | option: Outward date + SR ID + Asset (CI) + Device serial + Part + Part serial | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-outward (#/registers/outward) | option: Gate pass no. + Sent on + Courier + Location + Remarks | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-outward (#/registers/outward) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-outward (#/registers/outward) | column / status: ID + Date | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | column / status: SR ID | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | column / status: Asset (CI) | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | column / status: Part + Part serial | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | column / status: Gate pass | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-outward (#/registers/outward) | column / status: Sent + Sent to | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-rma (#/registers/rma) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-rma (#/registers/rma) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-rma (#/registers/rma) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-rma (#/registers/rma) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-rma (#/registers/rma) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-rma (#/registers/rma) | option: Faulty part return | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | option: Vendor + Fault category + Model + Year logged + Asset link + Data quality | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | option: RMA no. + Vendor case ID + Vendor + Linked call (SR ID) | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-rma (#/registers/rma) | option: Device model + Device serial + Asset (CI) + Location | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-rma (#/registers/rma) | option: Fault + Fault category + Faulty part serial | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-rma (#/registers/rma) | option: Logged on + Replacement received on + Replacement serial + Faulty part returned on + Delivery challan no. + Gate pass no. + Remarks | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-rma (#/registers/rma) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-rma (#/registers/rma) | column / status: Line + RMA no. | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | column / status: Vendor + Model | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | column / status: Asset (CI) | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | column / status: Fault + Category | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | column / status: Logged + Replaced + Returned | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | column / status: Return | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | column / status: Days to replace | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-rma (#/registers/rma) | column / status: Awaiting return | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-rma (#/registers/rma) | column / status: Returned | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/badge.js |
| registers | reg-engineers (#/registers/engineers) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-engineers (#/registers/engineers) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-engineers (#/registers/engineers) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-engineers (#/registers/engineers) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-engineers (#/registers/engineers) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-engineers (#/registers/engineers) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-engineers (#/registers/engineers) | option: Roster status + Mapping + Skill + Deployed at + Gender + Onboarding | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-engineers (#/registers/engineers) | option: Full name + Mobile number + Company e-mail + Personal e-mail | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-engineers (#/registers/engineers) | option: Designation + Level + Skill category + Duty pattern + Education + Certifications | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-engineers (#/registers/engineers) | option: Bank name + Account number + IFSC code + EPFO / UAN number + ESIC number | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-engineers (#/registers/engineers) | option: Shirt size + Trouser size + Jacket size + Remarks | yes | yes | yes | yes | pending-spec | app/edit.py |
| registers | reg-engineers (#/registers/engineers) | option: Upload + Replace | yes | yes | yes | yes | pending-spec | frontend/src/js/views/eng-docs.js |
| registers | reg-engineers (#/registers/engineers) | option: Remove | yes | yes | yes | yes | pending-spec | frontend/src/js/views/eng-docs.js |
| registers | reg-engineers (#/registers/engineers) | option: Valid until | yes | yes | yes | yes | pending-spec | frontend/src/js/views/eng-docs.js |
| registers | reg-engineers (#/registers/engineers) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-engineers (#/registers/engineers) | column / status: ECODE + Name + Designation | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-engineers (#/registers/engineers) | column / status: Roster status | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-engineers (#/registers/engineers) | column / status: Skill + Deployed at | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-engineers (#/registers/engineers) | column / status: Assets + Open calls | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-engineers (#/registers/engineers) | column / status: Onboarding | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-engineers (#/registers/engineers) | column / status: On file | yes | yes | yes | yes | pending-spec | frontend/src/js/views/eng-docs.js |
| registers | reg-engineers (#/registers/engineers) | column / status: Expires soon | yes | yes | yes | yes | pending-spec | frontend/src/js/views/eng-docs.js |
| registers | reg-engineers (#/registers/engineers) | column / status: Expired + Missing | yes | yes | yes | yes | pending-spec | frontend/src/js/views/eng-docs.js |
| registers | reg-employees (#/registers/employees) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-employees (#/registers/employees) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-employees (#/registers/employees) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-employees (#/registers/employees) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-employees (#/registers/employees) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-employees (#/registers/employees) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-employees (#/registers/employees) | option: Designation + Level + Discipline + Section + Location + Technical / non-technical + Gender + Retirement year | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-employees (#/registers/employees) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| registers | reg-employees (#/registers/employees) | column / status: CPF no. + Name | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-employees (#/registers/employees) | column / status: Designation + Level + Discipline + Section | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-employees (#/registers/employees) | column / status: Location | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | reg-employees (#/registers/employees) | column / status: Joined ONGC + Retires | yes | yes | yes | yes | pending-spec | app/datasets.py |
| registers | replace (#/help/replace) | option: Replace asset | yes | yes | yes | yes | pending-spec | frontend/src/js/views/asset-lifecycle.js, frontend/src/js/views/record.js, app/lifecycle.py |
| registers | replace (#/help/replace) | option: Redeploy asset | yes | yes | yes | yes | pending-spec | frontend/src/js/views/asset-lifecycle.js, frontend/src/js/views/record.js, app/lifecycle.py |
| registers | replace (#/help/replace) | option: Review changes + Back + Continue + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/views/asset-lifecycle.js, frontend/src/js/views/record.js, app/lifecycle.py |
| registers | replace (#/help/replace) | option: End of life / obsolete + User upgrade + Failed beyond repair + Condemned / written off + Lost or stolen | yes | yes | yes | yes | pending-spec | app/lifecycle.py |
| registers | replace (#/help/replace) | column / status: -RET- | yes | yes | yes | yes | pending-spec | app/lifecycle.py |
| registers | software (#/help/software) | option: Add observation | yes | yes | yes | yes | pending-spec | frontend/src/js/views/sw-tab.js, frontend/src/js/views/record.js |
| registers | software (#/help/software) | column / status: BigFix report + Trend Micro report | yes | yes | yes | yes | pending-spec | frontend/src/js/views/sw-tab.js, frontend/src/js/views/record.js |
| registers | software (#/help/software) | column / status: Check script + Entered by hand | yes | yes | yes | yes | pending-spec | frontend/src/js/views/sw-tab.js, frontend/src/js/views/record.js |
| registers | software (#/help/software) | column / status: Sources disagree | yes | yes | yes | yes | pending-spec | frontend/src/js/views/sw-tab.js, frontend/src/js/views/record.js |
| registers | software (#/help/software) | column / status: Latest by source + Windows update history + Network + Failed Windows updates + Installed software + All observations | yes | yes | yes | yes | pending-spec | frontend/src/js/views/sw-tab.js, frontend/src/js/views/record.js |

## dashboards

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| dashboards | dash-assets (#/dashboard/assets) | option: Download / share | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-assets (#/dashboard/assets) | option: PDF document + Excel workbook | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-assets (#/dashboard/assets) | option: Send by e-mail… | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-assets (#/dashboard/assets) | option: Attach PDF + Attach Excel workbook + Send + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Assets | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Deployed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Cover expired | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Cover renewal due (≤ 90 days) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: PM scheduled | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Users not in HR | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Assets by class | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Status | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: AMC / warranty cover + Cover type | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Preventive maintenance this quarter | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Top locations + Operating systems + Makes + Installed by year | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Most common data-quality flags | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Cover needing attention | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Assets per engineer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Network and users | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-assets (#/dashboard/assets) | column / status: Cover ending, next 12 months + Added and removed, last 90 days | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-assets.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | option: Download / share | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-calls (#/dashboard/calls) | option: PDF document + Excel workbook | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-calls (#/dashboard/calls) | option: Send by e-mail… | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-calls (#/dashboard/calls) | option: Attach PDF + Attach Excel workbook + Send + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Calls raised, unresolved | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Waiting for a part | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Median age of open calls | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Average time to close | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Calls this month | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Repeat-failure assets | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Calls per month | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Open calls by age | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Most frequent problems + Asset class + Priority | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Oldest open calls | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Repeat failures | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Parts flow | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: OEM RMA (Cisco / Juniper) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: By engineer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Closed within | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-calls (#/dashboard/calls) | column / status: Turnaround by asset class + Calls by site + Last 30 days | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-calls.js, app/dashboards.py |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Download / share | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: PDF document + Excel workbook | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Send by e-mail… | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Attach PDF + Attach Excel workbook + Send + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Filter engineers by name, code or role | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Has open calls + On CIPL roster + Onboarding incomplete | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Rename… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Record resignation / transfer… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Record rejoining… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | option: Overview + Documents | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | column / status: CIPL engineers on roster | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | column / status: Open calls + Assets under care + PM pending | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | column / status: PM completion | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | column / status: Onboarding open | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | column / status: Engineer + Level + Assets + PM done | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | column / status: Calls + Avg close + Oldest open + Onboarding | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-engineers (#/dashboard/engineers) | column / status: Call workload + Onboarding status of the roster | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-engineers.js |
| dashboards | dash-pm (#/pm) | option: Download / share | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-pm (#/pm) | option: PDF document + Excel workbook | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-pm (#/pm) | option: Send by e-mail… | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-pm (#/pm) | option: Attach PDF + Attach Excel workbook + Send + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| dashboards | dash-pm (#/pm) | option: PM to do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Assets in scope | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: PM completed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: PM to do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Completed late | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Time elapsed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Scheduled, no engineer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Not closed yet | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Progress by engineer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Completion per day | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: By asset class + By engineer + Pending by location | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |
| dashboards | dash-pm (#/pm) | column / status: Signed off by + Earlier quarters + Recently recorded | yes | yes | yes | yes | pending-spec | frontend/src/js/views/dash-pm.js, app/pm.py |

## maintenance

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| maintenance | maint-register (#/maint) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| maintenance | maint-register (#/maint) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| maintenance | maint-register (#/maint) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| maintenance | maint-register (#/maint) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| maintenance | maint-register (#/maint) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| maintenance | maint-register (#/maint) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| maintenance | maint-register (#/maint) | option: Reports | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | option: Receive asset | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | option: Needs attention | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | option: Status + Asset type + Priority + Engineer + Coverage + Problem + Fault found + Repair route + Outcome + Month received | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| maintenance | maint-register (#/maint) | column / status: Open jobs | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Awaiting part / vendor | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Over target days | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: NOC no pending + Reports not reviewed + Uncollected {} + days | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Avg days to hand over (30 d) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Job no + Received + Type + Asset + Make / model + Serial + Owner | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Problem + NOC ticket + Engineer + Coverage + Priority | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Status + Days | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Received + Under diagnosis + Under repair + Testing | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Awaiting part + With vendor | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Ready for hand over | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-register (#/maint) | column / status: Handed over + Cancelled | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/datasets.py, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Find by CPF no, name, host name or serial no | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Job no (automatic) + Received on (system date and time) + Received by | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Self (asset owner) + Sent through someone | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: CPF no of the person + Name + Their e-mail (optional, gets a copy) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Mobile no * + Office ext | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Owner's e-mail * | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Problem category * + Problem reported by the user * | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Priority | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Physical condition on receipt + Condition photos (up to 4) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Accessories received + Other | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: User agrees the disk may be formatted if needed {} | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Receive and print slip | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | option: Print slip again + Open job card + Register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | column / status: Asset (CI) + Type / model + Serial no + Host name + Owner / CPF no + Location | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | column / status: Coverage today | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | column / status: Repair history | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-receive (#/maint/new) | column / status: Yellow warning | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Receive + Diagnose + Repair + Test + Close report + Hand over | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: NOC ticket no + Save + Update | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Assign + Change engineer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Fault category {} + Repair route * + Engineer's observations * + Root cause * + Save diagnosis | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: In-house repair + Part needed + Send unit to vendor / OEM + Not repairable | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Add action | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Set awaiting part… + Send to vendor… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Part received + Back from vendor | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Add part… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Part * + Old part serial + New part serial + Source + Covered under * + Cost (Rs) * + Vendor / OEM case or order ref + Faulty part | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Wrong line… + Mark as wrong | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Repair done - go to testing | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Pass + Fail + N/A + Test findings * | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Fail - back to repair + Pass - write closing report | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Final outcome * + Resolution summary * + Advice to the user + Turnaround (calculated) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Close report and send | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Asset owner {} + Someone else on the owner's behalf | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Accessories returned {} + Note (required if something is not returned) + Hand-over checks {} + User feedback + User remarks | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Hand over and close job | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Receipt slip + Diagnosis report + Hand-over note | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Resend | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | option: Mark report reviewed + Cancel job… + Reopen… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | column / status: Over target | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | column / status: Coverage at receipt | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | column / status: Turnaround | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | column / status: Timeline | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-job (#/maint/job) | column / status: Part + Old serial + New serial + Source + Covered under + Vendor / OEM ref + Faulty part | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-reports (#/maint/reports) | option: Register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-reports (#/maint/reports) | column / status: Turnaround by engineer (handed over) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-reports (#/maint/reports) | column / status: By asset type | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-reports (#/maint/reports) | column / status: Parts by coverage | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-reports (#/maint/reports) | column / status: Repeat repairs (2+ jobs in 90 days) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-reports (#/maint/reports) | column / status: Most-faulty models | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-lists (#/maint/lists) | option: Asset type (the box at the top) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-lists (#/maint/lists) | option: Add | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-lists (#/maint/lists) | option: Retire | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-lists (#/maint/lists) | option: Bring back | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-lists (#/maint/lists) | option: Register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |
| maintenance | maint-lists (#/maint/lists) | column / status: Problem categories (stage 1) + Accessories (stages 1 and 6) + Fault categories (stage 2) + Test checklist (stage 4) + Hand-over checks (stage 6) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/maint.js, app/maint.py |

## pm

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| pm | pm-todo (#/pm/work) | option: To do + Done + Everything + Problems to fix | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | option: All OK | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | option: Problem | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | option: All OK on these {} + Clear | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | option: PM done on + What is wrong? + Finish PM + Save problem | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | option: Search + Every engineer + Every class + Quarter | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | option: Create this quarter's list | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | option: Columns + What to check + Show more | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: Asset + Class + Engineer + Location + Used by | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: Result | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: To do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: Late | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: In progress | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: Finished | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: Done earlier (no checklist) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-todo (#/pm/work) | column / status: Cancelled | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-work.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: PM to do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: All OK… + Problem… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: Reading box with N/A | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: Remarks | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: Link call | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: Solved… + Mark as solved | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: Raise severity | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: Reopen… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | option: PM not needed… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | column / status: What to check | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | column / status: Result | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | column / status: Problems found | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | column / status: History + Earlier PM on this asset | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-details (#/pm/wo) | column / status: Due + Cover + Used by | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-wo.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-checks (#/pm/checklists) | option: PM to do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-checklists.js, app/pmwo.py |
| pm | pm-checks (#/pm/checklists) | column / status: Rules | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-checklists.js, app/pmwo.py |
| pm | pm-checks (#/pm/checklists) | column / status: Task | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-checklists.js, app/pmwo.py |
| pm | pm-checks (#/pm/checklists) | column / status: How often | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-checklists.js, app/pmwo.py |
| pm | pm-checks (#/pm/checklists) | column / status: Limits for readings | yes | yes | yes | yes | pending-spec | app/pmwo.py, frontend/src/js/views/pm-checklists.js |
| pm | pm-problems (#/pm/findings) | option: Open + Solved + All | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | option: Link call + SR ID | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | option: Solved… + What was done + Mark as solved | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | option: Raise severity | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | option: PM to do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | column / status: Open + Need a call | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | column / status: Critical | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | column / status: Major | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | column / status: Minor | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | column / status: Call needed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | column / status: Solved | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-problems (#/pm/findings) | column / status: Severity + Asset + Problem + Engineer + Call + Status | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-findings.js, frontend/src/js/views/pm-wo-common.js, app/pmwo.py |
| pm | pm-history (#/pm/history) | option: Snapshot | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | option: Every status + Search this quarter | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | option: Dashboard | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | option: Download / share + PDF document + Excel workbook + CSV (plain text) | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| pm | pm-history (#/pm/history) | column / status: Quarter + Period + Closed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: In scope | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: Completed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: Completed late | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: Scheduled (not done) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: Done % | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: By engineer + By asset class + Scheduled, not done - by location | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: PM recorded in the portal this quarter | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-history (#/pm/history) | column / status: Asset + Class + Engineer + Location + PM status + PM date + Done by + Signed by | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-history.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | option: Capture snapshot now | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | option: Close {} and open {} | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | option: Type ROLL OVER to confirm | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | option: The quarter has not ended {} cut over early | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | option: Dashboard | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | column / status: This quarter | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | column / status: Cycles | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | column / status: Open | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | column / status: Closed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | column / status: Snapshots | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-close (#/pm/cycles) | column / status: Assets affected + PM recorded this quarter + Still pending | yes | yes | yes | yes | pending-spec | frontend/src/js/views/pm-cycles.js, app/pm.py |
| pm | pm-worklist (#/registers/pm) | option: Search this register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| pm | pm-worklist (#/registers/pm) | option: Filters | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| pm | pm-worklist (#/registers/pm) | option: Clear all | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| pm | pm-worklist (#/registers/pm) | option: Show archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| pm | pm-worklist (#/registers/pm) | option: Columns | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| pm | pm-worklist (#/registers/pm) | option: Export CSV | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| pm | pm-worklist (#/registers/pm) | option: PM this quarter | yes | yes | yes | yes | pending-spec | app/datasets.py |
| pm | pm-worklist (#/registers/pm) | option: Class + Engineer + Location + Done by + Cover + Status | yes | yes | yes | yes | pending-spec | app/datasets.py |
| pm | pm-worklist (#/registers/pm) | column / status: Column heading | yes | yes | yes | yes | pending-spec | frontend/src/js/views/register.js, frontend/src/js/ui/facets.js, frontend/src/js/ui/columns.js, frontend/src/js/ui/table.js |
| pm | pm-worklist (#/registers/pm) | column / status: Asset (CI) + Class + Make / model + Location + Engineer + User | yes | yes | yes | yes | pending-spec | app/datasets.py |
| pm | pm-worklist (#/registers/pm) | column / status: PM | yes | yes | yes | yes | pending-spec | app/datasets.py |
| pm | pm-worklist (#/registers/pm) | column / status: PM date + Done by + Signed by | yes | yes | yes | yes | pending-spec | app/datasets.py |
| pm | pm-worklist (#/registers/pm) | column / status: Cover | yes | yes | yes | yes | pending-spec | app/datasets.py |

## reports

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| reports | report-builder (#/reports) | option: Register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Ready-made + Cover ending in 90 days + Assets per engineer and class + PM pending + Open calls by age + Calls per engineer per month + Engineer workload | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Filters + Match all filters + Match any filter | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Group and summarise + Then by… (optional) + Add a summary column… | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Columns + Find a column + All + None | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Blank columns + Add a blank column | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Sort + Default order | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Save… + Report name + Share with everyone who can sign in | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Saved reports + Delete saved report | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | option: Download / share | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | report-builder (#/reports) | option: PDF document + Excel workbook | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | report-builder (#/reports) | option: Send by e-mail… | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | report-builder (#/reports) | option: Attach PDF + Attach Excel workbook + Send + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | report-builder (#/reports) | column / status: Preview | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | column / status: Number of records | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | report-builder (#/reports) | column / status: File limits | yes | yes | yes | yes | pending-spec | frontend/src/js/views/reports.js, app/reports.py |
| reports | inventory-report (#/reports/inventory) | option: Analysis | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | option: Engineer | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | option: Download my Excel | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | option: Install the agent + Installed, needs attention + Probably the same machine + All my machines | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | option: Software on my machines | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | column / status: My machines checked + In the report + To install + Needs attention | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | column / status: Coverage | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | column / status: Rating + Finding + Action | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | column / status: High + Medium | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | column / status: Asset (CI) + Class + Model + User + Location + Status | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | column / status: Last report + Problem + What to do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | inventory-report (#/reports/inventory) | column / status: Asset (CI) in register + Name in report + Because | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-mine.js, app/inventory_match.py |
| reports | amc-mine (#/reports/amc) | option: Reason | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | option: Note | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | option: Send request for approval | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | option: Withdraw | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | option: Check a list | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | column / status: Asset (CI) + Serial no. + Class / type + Location | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | column / status: Request + Assets + Status + Decision | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | column / status: Removed from AMC | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-mine.js, app/amcremoval.py |
| reports | amc-mine (#/reports/amc) | column / status: Waiting for a decision | yes | yes | yes | yes | pending-spec | app/amcremoval.py, frontend/src/js/views/amc-list.js |
| reports | amc-mine (#/reports/amc) | column / status: Approved - waits for its date | yes | yes | yes | yes | pending-spec | app/amcremoval.py, frontend/src/js/views/amc-list.js |
| reports | amc-mine (#/reports/amc) | column / status: Removed | yes | yes | yes | yes | pending-spec | app/amcremoval.py, frontend/src/js/views/amc-list.js |
| reports | amc-mine (#/reports/amc) | column / status: Turned down | yes | yes | yes | yes | pending-spec | app/amcremoval.py, frontend/src/js/views/amc-list.js |
| reports | amc-mine (#/reports/amc) | column / status: Withdrawn + Reinstated | yes | yes | yes | yes | pending-spec | app/amcremoval.py, frontend/src/js/views/amc-list.js |
| reports | software-files (#/reports/inventory) | option: Download software report | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | option: Download endpoint report | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | option: Technical version for the central team | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | option: Download fill-in template | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | option: Saved result files (ankcheck_*.txt) + Upload results | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Recorded + Not recorded + Refused | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Machines + Installed software + Software and versions | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Source + Inspected + Data as of | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Windows + Windows build + Feature version + Last Windows update + Last Windows update on + Windows installed on + Last boot + Restart pending | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Trend Micro installed + Trend Micro version + Trend Micro status / name + Trend pattern + Trend pattern date + Defender signature | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Apex One server + Apex One port + Gateway update server + Gateway server + Trend proxy + Gateway site | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: ZENworks installed + ZENworks version + ZENworks status / name + BigFix installed + BigFix version | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: VPN + VPN version + SAP GUI version + Microsoft 365 account + Office version + Edge version + Chrome version + Firefox version | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Serial (from PC) + Manufacturer + Model + CPU + RAM GB + C: size GB + C: free GB + IP address + MAC address | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Last logged-on user + Local administrators + USB storage + Firewall + Remote Desktop on + Needs attention + Script version + Remarks | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Program + Version + Publisher + Where registered + Checked | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Results explained + Fix these first + PC list + Names not found | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: PC name + Result + What to do + PC last checked on + Remark + In central team list | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Not protected | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Partly protected | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Antivirus switched off | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Not known | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Probably protected | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Protected | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: About this report + Endpoint report + Verify first + Check these PCs + Not in register + Accuracy checks + All register machines | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Endpoint name (in the analysed file) + Object type (file) + Operating system (file) + Protection manager (file) | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: SENSOR ONLY / FULL SUITE + Based on + Confidence + Endpoint report compared with software inventory + Notes for the central team | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Console view: protection working + In an Apex One server list + Vision One console says + Console connection + Also in these centre reports + BigFix last report | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: PC checked (software inventory) + PC check date + Trend Micro on the PC + Product on the PC + Agent version on the PC + Trend services on the PC + Endpoint sensor (Basecamp) running on the PC + Other security software on the PC + Windows on the PC | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py, app/trend_investigation.py, frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-mine.js |
| reports | software-files (#/reports/inventory) | column / status: Where machines stand + Sensor only or both + Centre report reliability + By engineer + Action list + Sensor catch-up + Machine status + PC vs centre + Centre names not in register + Sources and method | yes | yes | yes | yes | pending-spec | app/trend_investigation.py |
| reports | software-files (#/reports/inventory) | column / status: Trend Micro status + Protection working + What is missing + Suggested next step | yes | yes | yes | yes | pending-spec | app/trend_investigation.py |
| reports | software-files (#/reports/inventory) | column / status: File names | yes | yes | yes | yes | pending-spec | app/swobs.py, app/endpoint_report.py |
| reports | downloads (#/reports) | option: Download / share | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | downloads (#/reports) | option: PDF document + Excel workbook | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | downloads (#/reports) | option: Send by e-mail… | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | downloads (#/reports) | option: Attach PDF + Attach Excel workbook + Send + Cancel | yes | yes | yes | yes | pending-spec | frontend/src/js/ui/share.js |
| reports | downloads (#/reports) | column / status: Asset dashboard + Call tracker dashboard + Engineer dashboard + Preventive maintenance dashboard | yes | yes | yes | yes | pending-spec | app/packs.py, app/export.py, app/routes_tools.py, frontend/src/js/views/register.js |
| reports | downloads (#/reports) | column / status: Register list as CSV | yes | yes | yes | yes | pending-spec | app/packs.py, app/export.py, app/routes_tools.py, frontend/src/js/views/register.js |
| reports | downloads (#/reports) | column / status: Report builder file | yes | yes | yes | yes | pending-spec | app/packs.py, app/export.py, app/routes_tools.py, frontend/src/js/views/register.js |
| reports | downloads (#/reports) | column / status: Barcode labels | yes | yes | yes | yes | pending-spec | app/packs.py, app/export.py, app/routes_tools.py, frontend/src/js/views/register.js |
| reports | downloads (#/reports) | column / status: Repair job papers | yes | yes | yes | yes | pending-spec | app/packs.py, app/export.py, app/routes_tools.py, frontend/src/js/views/register.js |
| reports | downloads (#/reports) | column / status: AMC removals + By quarter | yes | yes | yes | yes | pending-spec | app/amcremoval.py, app/inventory_match.py |
| reports | downloads (#/reports) | column / status: Effective date + Part of + Rate per quarter + Days not covered + Credit + Skipped because + Days kept out + Credit that stands + Verbal approval by | yes | yes | yes | yes | pending-spec | app/amcremoval.py, app/inventory_match.py |
| reports | downloads (#/reports) | column / status: Not installed - action list + Installed - needs attention + Probably the same machine + In report, not in register + How the totals add up + Full match | yes | yes | yes | yes | pending-spec | app/amcremoval.py, app/inventory_match.py |
| reports | downloads (#/reports) | column / status: Merged list + Sensor only + Not in console + Duplicates removed | yes | yes | yes | yes | pending-spec | app/amcremoval.py, app/inventory_match.py |
| reports | downloads (#/reports) | column / status: What the colours mean | yes | yes | yes | yes | pending-spec | app/export.py |
| reports | downloads (#/reports) | column / status: Red | yes | yes | yes | yes | pending-spec | app/export.py |
| reports | downloads (#/reports) | column / status: Yellow | yes | yes | yes | yes | pending-spec | app/export.py |
| reports | downloads (#/reports) | column / status: Blue | yes | yes | yes | yes | pending-spec | app/export.py |
| reports | downloads (#/reports) | column / status: Green | yes | yes | yes | yes | pending-spec | app/export.py |
| reports | downloads (#/reports) | column / status: Grey | yes | yes | yes | yes | pending-spec | app/export.py |
| reports | downloads (#/reports) | column / status: Dates and times | yes | yes | yes | yes | pending-spec | app/export.py |

## data

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| data | import (#/admin/import) | option: What is this file? | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | option: File (.xlsx) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | option: Data as of (optional) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | option: Upload and check | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | option: Converter report | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | option: Load into database… + Load now | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | option: Allow a large number of records to disappear (only if the file is meant to remove them) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | column / status: When + File + Kind + Size + Status + Safety backup | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | column / status: Staged | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | column / status: Checked | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | column / status: Loaded | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | import (#/admin/import) | column / status: Check failed + Load failed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-import.js, app/importer.py |
| data | match (#/admin/match) | option: File(s) from the centre (.xlsx or .csv) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Name of the tool | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Site prefix of the Asset (CI) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Asset classes to check + Target coverage (%) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Read the file(s) + Match against the register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Column boxes | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Excel for the team + PDF for management | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Open + Share with engineers | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Download ankcheck.bat + Make a new token (copies already on the share stop working) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | option: Expected Trend settings + Trend proxy (address:port) + Gateway update server + Gateway server + Apex One server + Apex One server port | yes | yes | yes | yes | pending-spec | frontend/src/js/views/sw-tab.js, frontend/src/js/views/inventory-match.js |
| data | match (#/admin/match) | column / status: Machines checked + In the report + Not in the report + Coverage | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Installed, need attention + Not in register | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Product + File(s) + Report date + Checked | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Rating + Finding + What to do | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Critical | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Needs attention | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Good + Information | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: By class + By engineer + By location + Models with most gaps + Operating systems (installed) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Not installed + Installed, needs attention + Probably the same machine + In report, not in register + Data checks + How totals add up | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Sent to engineers + Sent + No e-mail address + E-mail is off | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | match (#/admin/match) | column / status: Earlier analyses + Shared + Not shared | yes | yes | yes | yes | pending-spec | frontend/src/js/views/inventory-match.js, app/inventory_match.py |
| data | amc-remove (#/admin/amc) | option: Row click | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: Add all listed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: From a list + Paste or upload a list… + Download upload template | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: Reason + Same reason for every asset + Note | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: Effective date | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: Verbal approval given by | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: Override note (required) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: Remove from AMC | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | option: Requests | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | column / status: Asset (CI) + Serial no. + Class / type + Parts | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | column / status: Rate / qtr | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-basket.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-remove (#/admin/amc) | column / status: Can be removed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-list.js |
| data | amc-remove (#/admin/amc) | column / status: Cannot be removed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-list.js |
| data | amc-remove (#/admin/amc) | column / status: Not found + More than one asset | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-list.js |
| data | amc-requests (#/admin/amc-requests) | option: Show requests + All requests | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | option: Approve + Verbal approval given by + Effective date | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | option: Turn down | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | option: Cancel request | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | option: Reinstate selected + Select every asset that can be reinstated | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | option: Excel report | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | option: Remove from AMC | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | column / status: Waiting for a decision | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | column / status: Approved, waiting for date | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | column / status: Removed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | column / status: Turned down + Withdrawn + Reinstated | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | column / status: Credit due | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | column / status: Quarter + Assets removed + Parts + Reinstated + Credit that stands | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | amc-requests (#/admin/amc-requests) | column / status: Days + Credit + Reason | yes | yes | yes | yes | pending-spec | frontend/src/js/views/amc-requests.js, frontend/src/js/views/amc-picker.js, app/amcremoval.py |
| data | backup (#/admin/backup) | option: Back up now + Note | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | backup (#/admin/backup) | option: Back up automatically every day + Time of day + Automatic copies to keep + Save schedule | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | backup (#/admin/backup) | option: Verify | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | backup (#/admin/backup) | option: Download | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | backup (#/admin/backup) | option: Upload a backup | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | backup (#/admin/backup) | option: Restore… + Type RESTORE to confirm | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | backup (#/admin/backup) | column / status: When + Type + File + Size | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | backup (#/admin/backup) | column / status: Manual + Automatic + Before restore + Before import + Uploaded | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-backup.js, app/backup.py |
| data | update (#/admin/update) | option: Release package + Upload package | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | option: Install… + Type UPDATE to confirm | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | option: I understand this is an OLDER version than the one running | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | option: Discard | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | option: Go back + Type ROLLBACK to confirm | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | option: Download update log | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Running version + Previous version | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Update service running | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Update service not answering + Not enabled on this server | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Signature valid | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Signature NOT valid | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Check the package + Back up the database + Load the new version + Restart the portal + Wait until it is healthy | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Updated | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Rolled back + Failed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: In progress + Waiting | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |
| data | update (#/admin/update) | column / status: Earlier updates | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-update.js, app/update.py |

## admin

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| admin | users (#/admin/users) | option: Add user + User name + Full name + E-mail (for notifications, optional) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Sync from roster | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Group | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Linked engineer (optional) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Calls / Inward / Outward / OEM RMA access + No access + Read-only + Full access (view, add, edit) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Maintenance register (repairs) + Engineer (own repair jobs) + Helpdesk (receive, assign, hand over) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Asset dashboard / register / reports access + View the whole fleet (dashboard, register, reports) - no editing + View the whole fleet, and edit / add / archive any asset | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Extended access | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Account is active (can sign in) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Reset password + Reset and show + Reset and e-mail + Copy | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Unlock | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Reset two-factor sign-in | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Domain sign-in + Domain sign-in is on + Domain controller + Port + Domain short name + Search bases + Use a simple LDAP bind instead of NTLM (the password then crosses the network readable) + Test connection | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Security settings + Save settings | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Sign out after inactivity + Longest session | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Minimum password length + Passwords remembered (cannot be reused) + Password expires after (0 = never) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Failed sign-ins before lock-out + Lock-out duration | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | option: Unused starting password expires after (0 = never) + Administrators must use two-factor sign-in | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | column / status: User name + Name + Group + Status + Two-factor + E-mail + Last sign-in | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | column / status: Active | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | column / status: Must change password | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | column / status: Locked | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | column / status: Starting password expired | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | column / status: Deactivated | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | users (#/admin/users) | column / status: Forgotten-password requests | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-users.js, app/auth.py, app/routes_auth.py |
| admin | email (#/admin/email) | option: E-mail is switched on (notifications and sharing can send) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | option: Mail server + Port + Connection security + User name (if the server needs one) + Password | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | option: Sender address + Sender name + Portal address (shown in e-mails) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | option: Save + Send a test message to + Send test | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | option: Automatic notifications + Also send to + Preview | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | option: Look back (days) + Cover ends within (days) + Older than (days) | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | column / status: PM kick-off + PM weekly reminder | yes | yes | yes | yes | pending-spec | app/mailer.py |
| admin | email (#/admin/email) | column / status: PM quarter needs closing | yes | yes | yes | yes | pending-spec | app/mailer.py |
| admin | email (#/admin/email) | column / status: New asset assigned + Asset removed | yes | yes | yes | yes | pending-spec | app/mailer.py |
| admin | email (#/admin/email) | column / status: Cover expired + Cover expiring soon | yes | yes | yes | yes | pending-spec | app/mailer.py |
| admin | email (#/admin/email) | column / status: Call assigned + Overdue open calls + Spare part received | yes | yes | yes | yes | pending-spec | app/mailer.py |
| admin | email (#/admin/email) | column / status: Asset user not in HR master + Onboarding pending | yes | yes | yes | yes | pending-spec | app/mailer.py |
| admin | email (#/admin/email) | column / status: AMC removal request waiting | yes | yes | yes | yes | pending-spec | app/mailer.py |
| admin | email (#/admin/email) | column / status: Recent messages | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | column / status: Sent | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | column / status: Failed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | email (#/admin/email) | column / status: Skipped | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-email.js, app/mailer.py |
| admin | activity (#/admin/activity) | option: Search this log | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-activity.js, frontend/src/js/views/list-page.js |
| admin | activity (#/admin/activity) | option: User + Activity + Hostname | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-activity.js, frontend/src/js/views/list-page.js |
| admin | activity (#/admin/activity) | option: Show more | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-activity.js, frontend/src/js/views/list-page.js |
| admin | activity (#/admin/activity) | column / status: When + User + Activity + Target | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-activity.js, frontend/src/js/views/list-page.js |
| admin | activity (#/admin/activity) | column / status: Detail + From | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-activity.js, frontend/src/js/views/list-page.js |
| admin | activity (#/admin/activity) | column / status: Succeeded | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-activity.js, frontend/src/js/views/list-page.js |
| admin | activity (#/admin/activity) | column / status: Failed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/admin-activity.js, frontend/src/js/views/list-page.js |
| admin | integrity (#/integrity) | option: Sample record link | yes | yes | yes | yes | pending-spec | frontend/src/js/views/integrity.js, app/integrity.py |
| admin | integrity (#/integrity) | column / status: Pass | yes | yes | yes | yes | pending-spec | frontend/src/js/views/integrity.js, app/integrity.py |
| admin | integrity (#/integrity) | column / status: Needs review | yes | yes | yes | yes | pending-spec | frontend/src/js/views/integrity.js, app/integrity.py |
| admin | integrity (#/integrity) | column / status: Fails | yes | yes | yes | yes | pending-spec | frontend/src/js/views/integrity.js, app/integrity.py |
| admin | integrity (#/integrity) | column / status: Every call points to a known asset + Every part received belongs to a logged call + Every faulty part sent belongs to a logged call + Every faulty part sent points to a known asset + OEM RMA cases are linked to an asset | yes | yes | yes | yes | pending-spec | app/integrity.py |
| admin | integrity (#/integrity) | column / status: Every component has its parent asset + Every component is linked to a device + Keys are unique | yes | yes | yes | yes | pending-spec | app/integrity.py |
| admin | integrity (#/integrity) | column / status: Asset users exist in the HR master + Assets are not held by retired users + Users retiring within a year | yes | yes | yes | yes | pending-spec | app/integrity.py |
| admin | integrity (#/integrity) | column / status: Every engineer name is registered + Engineers are on the CIPL roster + Call dates are consistent | yes | yes | yes | yes | pending-spec | app/integrity.py |
| admin | integrity (#/integrity) | column / status: Each IP address field holds one valid address + No two assets share an IP address + Hostnames are unique | yes | yes | yes | yes | pending-spec | app/integrity.py |
| admin | integrity (#/integrity) | column / status: Installation date is recorded + Assets in use are under cover + Assets have been physically checked in the last year | yes | yes | yes | yes | pending-spec | app/integrity.py |
| admin | integrity (#/integrity) | column / status: Assets removed from AMC carry no rate + Assets under AMC have a rate | yes | yes | yes | yes | pending-spec | app/integrity.py |
| admin | integrity (#/integrity) | column / status: Data freshness + Dataset + Snapshot + Rows | yes | yes | yes | yes | pending-spec | frontend/src/js/views/integrity.js, app/integrity.py |
| admin | integrity (#/integrity) | column / status: Masters files vs database + File / sheet + In file + In DB | yes | yes | yes | yes | pending-spec | frontend/src/js/views/integrity.js, app/integrity.py |
| admin | changelog (#/audit) | option: Search this log | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | option: Register + Action + Changed by | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | option: Show more | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | column / status: When + Record + Change + Reason + From | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | column / status: Changed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | column / status: Created | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | column / status: Archived | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | column / status: Restored | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | column / status: Override removed | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |
| admin | changelog (#/audit) | column / status: Follow-on update + Event | yes | yes | yes | yes | pending-spec | frontend/src/js/views/audit.js, frontend/src/js/views/list-page.js |

## reference

| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |
|---|---|---|---|---|---|---|---|---|
| reference | statuses (#/help/statuses) | column / status: Red | yes | yes | yes | reference list | not needed | ../tools/itam_rules.py, app/pm.py, app/maint.py |
| reference | statuses (#/help/statuses) | column / status: Yellow | yes | yes | yes | reference list | not needed | ../tools/itam_rules.py, app/pm.py, app/maint.py |
| reference | statuses (#/help/statuses) | column / status: Blue | yes | yes | yes | reference list | not needed | ../tools/itam_rules.py, app/pm.py, app/maint.py |
| reference | statuses (#/help/statuses) | column / status: Green | yes | yes | yes | reference list | not needed | ../tools/itam_rules.py, app/pm.py, app/maint.py |
| reference | statuses (#/help/statuses) | column / status: Grey | yes | yes | yes | reference list | not needed | ../tools/itam_rules.py, app/pm.py, app/maint.py |
| reference | statuses (#/help/statuses) | column / status: Icon and word | yes | yes | yes | reference list | not needed | ../tools/itam_rules.py, app/pm.py, app/maint.py |
| reference | glossary (#/help/glossary) | term: Account | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Administrator | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Agent | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: AMC | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Archive | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Asset | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Asset (CI) | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Backup | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Badge | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Call | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: CIPL | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Class | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Column | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Component | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Cover | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Coverage | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: CPF number | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Credit | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Dashboard | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Diagnosis | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Domain sign-in | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Effective date | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Engineer | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Export | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Filter | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Gate pass | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Hand over | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Helpdesk | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Import | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Inward | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Job | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: KPI | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: OEM | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Outward | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Override | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Part | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Permission / access | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: PM (preventive maintenance) | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Quarter | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Record | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Redeploy | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Register | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Report | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Restore | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: RMA | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Roster | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Row | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Save | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Serial number | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Severity | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Sign in / sign out | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Snapshot | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: SR ID | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Stage | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Status | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Surplus | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Two-factor sign-in | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: User | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Vendor | yes | yes | yes | reference list | not needed | app/datasets.py |
| reference | glossary (#/help/glossary) | term: Warranty | yes | yes | yes | reference list | not needed | app/datasets.py |

# Offline approval-flow pilot

Windows Python 3.9+ standard library only. This is a **local simulation** for synthetic Guli Relationship Manager `FOLLOWUP` and `CONTACTS` scopes. All displayed identities use `SIMULATED_LOCAL_ROLE`: command arguments are role labels, not authentication. The code has no network client, Bot/WeChat adapter, subprocess call, or real dispatch. The `handover` command only records a simulated local state change.

Run from the scratch-copy root. All input and database paths must stay inside this scratch copy. The copied `scripts/`, `protocol/`, and existing tests are reference material and are not invoked.

## Walkthrough (PowerShell)

```powershell
New-Item -ItemType Directory -Force approval_pilot/demo | Out-Null
Set-Content -Encoding utf8 approval_pilot/demo/requirements.txt 'Synthetic FOLLOWUP: record a next-contact date; no real contacts.'
Set-Content -Encoding utf8 approval_pilot/demo/prototype.html '<html><body>FOLLOWUP synthetic screen</body></html>'
Set-Content -Encoding utf8 approval_pilot/demo/acceptance.json '{"date_saved":"pass","scope_only":"pass"}'

$db = 'approval_pilot/demo/pilot.db'
python -B approval_pilot/pilot.py --db $db release --scope FOLLOWUP --actor writer --reason 'initial synthetic package' --requirements approval_pilot/demo/requirements.txt --prototype approval_pilot/demo/prototype.html --acceptance approval_pilot/demo/acceptance.json
python -B approval_pilot/pilot.py --db $db status --scope FOLLOWUP
```

Copy the exact `version` and `digest` from `release` output into the next commands. Customer confirms first; a different owner approves separately.

```powershell
$v = 1
$d = '<paste exact digest>'
python -B approval_pilot/pilot.py --db $db confirm --scope FOLLOWUP --version $v --digest $d --actor customer_a --reason 'synthetic confirmation'
python -B approval_pilot/pilot.py --db $db approve --scope FOLLOWUP --version $v --digest $d --actor owner_b --reason 'synthetic approval'
python -B approval_pilot/pilot.py --db $db claim --scope FOLLOWUP --version $v --digest $d --attempt A01 --actor executor_c
```

Create synthetic evidence for that exact scope, release, digest, attempt, and every expected acceptance value. This pilot records the evidence bytes; it does not run the prototype or tests for you.

```powershell
$evidence = @{ scope='FOLLOWUP'; version=$v; release_digest=$d; attempt='A01'; checks=@{ date_saved='pass'; scope_only='pass' } } | ConvertTo-Json -Compress
Set-Content -Encoding utf8 approval_pilot/demo/evidence.json $evidence
python -B approval_pilot/pilot.py --db $db submit --scope FOLLOWUP --attempt A01 --actor executor_c --evidence approval_pilot/demo/evidence.json
python -B approval_pilot/pilot.py --db $db verify --scope FOLLOWUP --attempt A01 --actor verifier_d
python -B approval_pilot/pilot.py --db $db handover --scope FOLLOWUP --attempt A01
```

For a major change, edit a *new input file* for requirements, prototype, or acceptance, then run `major-change` with all three file paths. The new scoped version becomes current in the same SQLite transaction; `FOLLOWUP` claims and handovers are paused until customer and owner approve the new digest. `CONTACTS` is unaffected. Permission, data workflow, timeline, scope, and acceptance changes all use this path. Unknown changes also use this path or are rejected.

```powershell
python -B approval_pilot/pilot.py --db $db major-change --scope FOLLOWUP --actor writer --reason 'changed timeline' --requirements approval_pilot/demo/requirements-v2.txt --prototype approval_pilot/demo/prototype.html --acceptance approval_pilot/demo/acceptance.json
```

`minor-note` only appends an administrative note or a short grammar-only cosmetic annotation; it cannot edit any release bytes. Use `--kind administrative_note` or `--kind cosmetic_note`, with `--note`, `--reason`, and `--actor`. A note that would change the baseline must use `major-change`. `reject --role customer|owner` records a terminal decision for that role and version. To revise a rejected package, create a new release. `rollback --from-version N` copies historical bytes into a **new pending version**; it never reuses historical approvals. Each claim requires a unique attempt ID within a scope.

```powershell
python -B approval_pilot/pilot.py --db $db minor-note --scope FOLLOWUP --actor editor --kind administrative_note --note 'meeting reference 7' --reason 'filing'
# Use these on a pending release; replace $v and $d with that exact release:
python -B approval_pilot/pilot.py --db $db reject --scope FOLLOWUP --version $v --digest $d --actor customer_a --role customer --reason 'acceptance needs revision'
python -B approval_pilot/pilot.py --db $db rollback --scope FOLLOWUP --from-version 1 --actor writer --reason 'restore prior package for fresh approval'
```

The verifier must differ from the claiming executor. Verification compares the persisted evidence digest, current release and attempt fields, and the complete acceptance map. A stale or unverified attempt cannot reach simulated handover. The evidence map is synthetic self-reported input, so a passing pilot verification is **not** proof of product behavior or production identity.

```powershell
python -B approval_pilot/pilot.py --help
python -B approval_pilot/pilot.py --db $db major-change --help
python -B -m unittest -v test_pilot.py
```

Run the test command from `approval_pilot/`. CLI help and error text use ASCII. SQLite state and release/evidence bytes persist in the chosen local database. Keep the database file private: this pilot has no authenticated identity or tamper-resistant storage layer.

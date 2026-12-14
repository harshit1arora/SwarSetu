# Local evaluation and handoff

Reference build 86d07bc. Use the same synthetic workbook and harness for both builds. Keep result files outside the checkout, as they contain synthetic financial details. Do not run this against a customer database.

From the project root, set SWARSETU_STANDIN_XLSX to the stand-in workbook and PYTHON_DOTENV_DISABLED to 1. For the reference build copy tools/expanded.py and both PSV inputs into a disposable archive of the reference commit.

```
python tools/expanded.py ../expanded-before.json
python tools/expanded.py --final ../final-before.json
```

On the revised build run the same commands with expanded-after.json and final-retest.json. The report also takes final-after.json, the extra set's original run prior to broadening OTP scam detection. Preserve that historical file separately.

```
python tools/expanded_report.py ..
python tools/audit_values.py ../expanded-before.json ../final-before.json ../expanded-after.json ../final-retest.json
python tools/bench_sessions.py
python -m unittest discover -s tests -t .
```

The 663-turn set covers 90 synthetic rows. The additional 52 turns include one repeated Punjabi question. Outcomes are automated checks. The value audit reads currency symbols and percentages, and flags extraneous numbers even when they are true of another product. It does not verify prose or spoken audio. The local harness substitutes a paired test account and bypasses a shared loopback rate limit inside the test process. No provider traffic is needed.

## Operator handoff

Set TURN_URLS to a comma-separated list of turn or turns URLs for an approved relay and COTURN_SECRET to a shared secret of at least 32 characters in the server environment. Only a claimed live case can request temporary credentials. Leave unset for direct WebRTC. Validate externally with two isolated networks and confirm a relay candidate before relying on it. No public TURN service is configured by default.

## Release gates

Test Android with real speech, pauses, noise and interruptions. Measure from end of speech to audible response under load. Verify carrier inbound routing separately if required. Validate cross-network handoff, provider failover, retention policy, access controls, costs and load on the intended deployment. Reconcile the synthetic workbook and team knowledge sources with approved materials. Use a separately authored blind set for a generalization claim.

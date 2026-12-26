# Frappe Imaging Worklist

[راهنمای فارسی](docs/fa.md) · [Test runs](https://github.com/kamyarnaderi/frappe-imaging-worklist/actions) · [Contributing](CONTRIBUTING.md)

A service order requests a CT study. A file arrives with the right accession number but the wrong modality. Should it move to the review queue? This small Frappe app checks the handoff against a separate acquisition record before submission.

**Educational sandbox for synthetic inputs only.** No patient fields, pixel processing, clinical interpretation, billing, network listener or live PACS connection. This is a workflow exercise, not a DICOM Modality Worklist server. Validation cannot anonymize data.

## Try three cases

Use a fresh Python 3.10+ environment in this repository. Installation downloads a hash-pinned [Frappe Imaging Refs](https://github.com/kamyarnaderi/frappe-imaging-refs/releases/tag/v0.2.0) wheel. The demo itself runs offline.

```sh
python -m pip install .
python -m imaging_worklist
python -m unittest discover -s tests -v
```

```text
Ready for review
Hold: Modality mismatch.
Hold: Frame exceeds the instance frame count.
```

## From order to review

| Stage | Evidence | Rule |
| --- | --- | --- |
| Demo Imaging Order | Ticket, requested modality, study UID | Submit the request separately. |
| Demo Acquisition | Accession, modality, study, series, SOP instance and frame count | Build from [generated DICOM JSON](imaging_worklist/__main__.py). |
| Demo Imaging Handoff | Links to both records and a specific frame | Read both records as the current user, require submitted status, then compare every reference. |

The [server hook](imaging_worklist/adapter.py) runs on submission. A mismatch stops the submission. A successful handoff records **Ready for review**. A unique link limits each order to one handoff, including drafts. Correct an existing draft before retrying. This demo does not implement cancellation and replacement.

```python
from imaging_worklist import Acquisition, Evidence, Order, reconcile
from imaging_worklist.__main__ import metadata

order = Order("DEMO-0001", "CT", "2.25.101")
scan = Acquisition.from_metadata(metadata())
assert reconcile(order, scan, Evidence("2.25.102", "2.25.103", 12)) == "Ready for review"
```

The parser reads accession (0008,0050), modality (0008,0060) and four reference fields. Missing frame count defaults to one. The demo accepts CT, MR and US, tickets of the form DEMO-0001 and a restricted 2.25 study namespace. The source must be independently supplied. Shape checks alone cannot prove identity or provenance.

## Exercise: two series in the same study

Keep the same synthetic order, accession, modality and study UID, but imagine a
second acquisition with a different Series Instance UID (0020,000E) and SOP
Instance UID (0008,0018). Both instances contain 12 frames. Copy the generated
metadata and change only those two identifiers:

```python
from imaging_worklist import Acquisition, Evidence, Order, WorklistError, reconcile
from imaging_worklist.__main__ import metadata

order = Order("DEMO-0001", "CT", "2.25.101")
first = Acquisition.from_metadata(metadata())
second = Acquisition.from_metadata(metadata() | {
    "0020000E": {"vr": "UI", "Value": ["2.25.104"]},
    "00080018": {"vr": "UI", "Value": ["2.25.105"]},
})

print(reconcile(order, second, Evidence("2.25.104", "2.25.105", 12)))
try:
    # The instance and frame are correct, but the series UID is stale.
    reconcile(order, second, Evidence(first.source.series_uid, "2.25.105", 12))
except WorklistError as error:
    print("Hold:", error)
```

```text
Ready for review
Hold: Series mismatch.
```

Frames are numbered within an instance. Frame 12 exists in both examples,
but the first series UID cannot identify the second acquisition. The study
match and valid frame number do not compensate for the series mismatch. This
exercise compares independent synthetic acquisitions; it does not submit two
handoffs for the same order or use actual DICOM files.

## Reproduce the Frappe integration

Run `bash integration/run.sh` with Docker, curl, shasum and OpenSSL. The runner creates a private Docker network, MariaDB and Redis, installs the app on a new Frappe v16 site using `frappe/erpnext:v16.64.1`, then creates three [sandbox DocTypes](integration/site_test.py). It removes its containers and network on exit. The schema is a test fixture and is not installed on existing sites. The app alone registers the hook.

CI exercises Python 3.10 and 3.13, the frame limit, Guest access, successful submission and duplicate handoffs. Other framework versions are unverified.

## Roadmap

- [x] Add an exercise for two series in the same study.
- [ ] Model a reviewed correction without overwriting the first handoff.

[MIT license](LICENSE)

Place files manually in a folder named oshima, stanford, lbnl, purdue, ucl, or rock_impact_4tu. This project never downloads datasets.

Important: check_external.py inspects files but does not guess which waveform column, sample rate, or pick column they contain. To enable a dataset loader, create lab_manifest.csv in that dataset folder with exactly one row and these columns:

waveform_file,sample_rate_hz,channel,picks_file,picks_column,picks_unit

Use this header in `lab_manifest.csv`, then fill values only after inspecting the files:
waveform_file,sample_rate_hz,channel,picks_file,picks_column,picks_unit

Files may be CSV, TXT, MAT, NPZ, XLSX, or XLS. For CSV/TXT, channel/picks_column can be a header name or an explicit zero-based column number for a headerless file. For MAT/NPZ, they name the array. For spreadsheet inputs, optionally add a `sheet` or `picks_sheet` column. Picks may be expressed in seconds or sample indices. The importer accepts one continuous 1-D waveform and its pick list per manifest; all paths must remain inside that dataset folder. Sample rates below 2000 Hz are rejected. The waveform must contain enough duration for full one-second windows, with both picked events and quiet background at least two seconds from every pick.

Dataset notes:
- Oshima: Mendeley Data DOI 10.17632/grpxc5fty2.1. The published package includes event waveform `.aew` files, catalogues and setup text. AEW files are triggered snippets, not necessarily continuous one-second traces; they need an explicitly verified conversion before this trainer can use them.
- Stanford: request access from the authors, then inspect waveform and pick files. Published event snippets should not be treated as continuous traces without a justified conversion.
- LBNL: https://gdr.openei.org/submissions/1874. Check the license and inspect the workbook/waveform metadata before mapping it.
- Rock Impact 4TU: DOI 10.4121/14343902.v1. Excluded from training by config.
- Purdue and UCL are optional inspection-only folders and excluded from training by config.

After placing files and writing a verified manifest, run `python check_external.py`. Only a dataset with a valid declared layout and usable positive and negative windows reports READY.

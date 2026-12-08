# ExcelCSV feedstock compatibility checks

After the official Linux and Windows package builds succeed for a recipe update, run this workflow in the fork with the upstream Actions run ID while its artifacts are available.

```sh
gh workflow run verify-upstream-packages.yml -R ssyunuss/excelcsvparsehelper-feedstock -f run_id=RUN_ID
```

The workflow checks the upstream repository, workflow, run, commit, and artifact digests. It takes the workbook test from the exact packages in that run. The matrix installs those candidates on Linux x86-64, Intel macOS, and Windows x64 with Python 3.11 through 3.15. Two solver checks also select the candidate on Apple Silicon and ARM Linux when the published locking metapackage is requested.

If GitHub reruns only a failed job, the successful run can reuse the other job’s artifact from the same commit. If the fork's default token cannot download the upstream artifacts, the collection step can use a dedicated `UPSTREAM_ACTIONS_READ` secret with Actions read access to the upstream feedstock. The install and test jobs use the fork's read-only workflow permissions.

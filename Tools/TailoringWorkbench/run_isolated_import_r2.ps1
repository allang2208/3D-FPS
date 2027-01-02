# Archived workbench host. Even -QaOnly used to publish all materials.
# Rebuilding a historical host must never publish into the five-tier catalog.
param([switch]$QaOnly)
throw "Legacy bulk publish retired (TF-SHARED-R01). See Docs/Production/FabricCloseout-20270101.md for fabrics and FW-STATIONS-R01 for workstation recovery."

gds read wd_reset_sync_flat.gds
load wd_reset_sync
select top cell
extract path ./ext
extract all
ext2sim labels on
ext2sim -p ./ext
extresist tolerance 0.01
extresist all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice extresist on
ext2spice -p ./ext -o wd_reset_sync_pex.spice
quit -noprompt

gds read wd_oscillater_flat.gds
load wd_oscillater
select top cell
extract path ./ext_wd_oscillater
extract all
ext2sim labels on
ext2sim -p ./ext_wd_oscillater
extresist tolerance 0.01
extresist all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice extresist on
ext2spice -p ./ext_wd_oscillater -o wd_oscillater_pex_magic.spice
quit -noprompt

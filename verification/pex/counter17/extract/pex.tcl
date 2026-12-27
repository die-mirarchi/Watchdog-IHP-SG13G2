gds read counter17_flat.gds
load counter17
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
ext2spice -p ./ext -o counter17_pex.spice
quit -noprompt

gds read schmitt_flat.gds
load schmitt
flatten schmitt_flat
load schmitt_flat
select top cell
extract path ./ext
extract all
ext2sim labels on
ext2sim -p ./ext
extresist tolerance 0.00001
extresist all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice extresist on
ext2spice -p ./ext -o schmitt_pex.spice
ext2spice extresist off
ext2spice -p ./ext -o schmitt_pex_c.spice
quit -noprompt

gds read WDI_INPUT_flat.gds
load WDI_INPUT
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
ext2spice -p ./ext -o WDI_INPUT_pex.spice
quit -noprompt

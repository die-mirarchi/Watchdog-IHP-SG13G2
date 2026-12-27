gds read comp_inf_flat.gds
load comp_inf
select top cell
extract path ./ext_comp_inf
extract all
ext2sim labels on
ext2sim -p ./ext_comp_inf
extresist tolerance 0.01
extresist all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice extresist on
ext2spice -p ./ext_comp_inf -o comp_inf_pex.spice
quit -noprompt

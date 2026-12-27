gds read wd_clkmon_flat.gds
load wd_clkmon
select top cell
extract path ./ext_wd_clkmon
extract all
ext2sim labels on
ext2sim -p ./ext_wd_clkmon
extresist tolerance 0.01
extresist all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice extresist on
ext2spice -p ./ext_wd_clkmon -o wd_clkmon_pex_magic.spice
quit -noprompt

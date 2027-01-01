# SPDX-License-Identifier: GPL-3.0-or-later
# Source via --command after Xschem has loaded and netlisted the target.
# Hex-encoded fields preserve all UTF-8 names including brackets and spaces.
proc pg_export {path} {
    set messages $path.erc
    # The top symbol need not occur in the instance list. Xschem can use
    # a library symbol ahead of a same-named file beside the schematic.
    set symbol [file normalize [abs_sym_path [file rootname [xschem get current_name]].sym]]
    set file [open $path.header w]
    fconfigure $file -encoding utf-8
    puts -nonewline $file $symbol
    close $file
    if {[file isfile $symbol]} {
        # Copy the bytes, including when a user library supplies a symlink.
        set src [open $symbol rb]
        set dst [open $path.symbol wb]
        try {
            fcopy $src $dst
        } finally {
            close $src
            close $dst
        }
    }
    set output [open $path w]
    try {
        foreach row [split [xschem instance_list] "\n"] {
            if {[llength $row] == 0} continue
            lassign $row id symbol kind
            set path [abs_sym_path $symbol]
            set ids [lindex [xschem expandlabel $id] 0]
            set columns [list $id $symbol $kind $path $ids {*}[lrange [xschem instance_coord $id] 4 5]]
            foreach attr {model w l m x y ng tramos} {
                lappend columns [xschem translate $id @$attr]
            }
            foreach {pin net} [lrange [xschem instance_nodemap $id] 1 end] {
                lappend columns [lindex [xschem expandlabel $pin] 0] [lindex [xschem expandlabel $net] 0]
            }
            set encoded {}
            foreach field $columns {
                lappend encoded [binary encode hex [encoding convertto utf-8 $field]]
            }
            puts $output [join $encoded "\t"]
        }
        # Generate the reference after sampling the resolved symbol.
        xschem netlist
        # The exit code of Xschem counts warnings about named but unused outputs as well. Penguin reads what they are.
        set file [open $messages w]
        fconfigure $file -encoding utf-8
        puts -nonewline $file [xschem get infowindow_text]
        close $file
        puts $output DONE
    } finally {
        close $output
    }
}
pg_export $::env(PENGUIN_EXPORT)

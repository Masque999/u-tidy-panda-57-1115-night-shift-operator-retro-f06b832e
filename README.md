# Night Shift Operator — Retro-Futuristic Mission Patch

A program that draws one original high-contrast retro-futuristic mission
patch for an autonomous night-shift AI operator: a cream robot operator
with glowing amber eyes under a crescent moon, ringed by an orbit swoosh
and a small satellite, over mid-century horizon stripes, inside a
stitched circular patch with bold block lettering.

## Run

```sh
python3 main.py
```

Writes `entry.png` (1024×1024, well under 1 MiB) into
`$MAKEFUN_OUTPUT_DIR` (default `/output`), then reads it back and
verifies the PNG signature, dimensions and size cap.

Standard library only — a small supersampling rasteriser (flat
screen-print palette, scanline polygons, stamped arcs, 5×7 block
lettering) plus a hand-rolled PNG encoder. Fully deterministic: two
runs produce byte-identical output.

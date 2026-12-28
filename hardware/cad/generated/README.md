# Generated CAD

Source: `cad.board.board.Board()`. Regenerate with
`just --justfile hardware/cad/justfile generate`; never edit these files.

- `board-case`, `tile-plate`, `hatch-cover`: the three printed parts as Blender model,
  picture and STL file. STL coordinates are millimetres, and every part lies on the bed at
  height 0 the way it is printed.
- `tile-plate-dark.stl` and `tile-plate-light.stl`: the same plate split at its change of
  colour, for a service that wants one file per colour. Use the whole plate or these two.
- `board-assembly`: the exact printed meshes with the circuit board from KiCad's checked
  `chess-board.glb` and all bought parts, finished, pulled apart and from below.
- `manifest.json`: what the mesh, fit and native checks measured.

Bought parts are drawn as boxes of the largest size their maker allows. These are checks of
shapes, no proof of a physical fit, of shrinkage or of approval for manufacture.

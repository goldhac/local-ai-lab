# Charts

Rebuild every PNG in [`media/charts`](../../media/charts/) from numbers typed into the scripts (each block names the doc
and section it came from; "chunk NN" in a footer means `docs/NN-*.md`).

```powershell
python -I scripts\charts\make_charts.py        # core-1 to core-6
python -I scripts\charts\make_post_charts.py   # CH01 to CH37
```

- Needs `matplotlib`. Writes 1200x675 PNGs to `LAB_CHART_OUT` (default `media/charts`), overwriting files of the same name.
  Set `LAB_CHART_OUT` to another folder to compare first.
- No network, no deletes.
- CH22, CH23 and CH38 are left out of the public copy: their labels describe the third-party papers I tested on.

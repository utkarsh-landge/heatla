"""Readable variant of map_label_2014_2018.png: identical drawing, color scale capped at the
99th percentile of the 287 LA rates; ZIPs above the cap are drawn in the top color."""
import runpy, pathlib
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize

ns = runpy.run_path(str(pathlib.Path(__file__).with_name("e_thresholds_map.py")), run_name="maplib")
lab, draw_map, OUT, la287 = ns["lab"], ns["draw_map"], ns["OUT"], ns["la287"]
v = lab.loc[sorted(la287), "excess_er_rate_per_10k"]
cap = float(np.percentile(v, 99))
norm = Normalize(vmin=0., vmax=cap, clip=True)
cmap = plt.get_cmap('YlOrRd')
fig, ax = plt.subplots(figsize=(7, 6.5), layout='constrained')
draw_map(ax, "excess_er_rate_per_10k", lambda x: cmap(norm(x)))
fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, shrink=.75, extend='max',
             label='Excess ER visits per 10,000 residents')
above = v[v > cap]
ax.set_title(f'UCLA published level-4 label, 2014–2018\n287 LA ZIPs; scale capped at 99th percentile ({cap:.1f}); '
             f'{len(above)} ZIPs above', fontsize=10)
fig.savefig(OUT / "map_label_2014_2018_capped_p99.png", dpi=220, bbox_inches='tight')
print("cap", round(cap, 2), "ZIPs above:", above.round(1).to_dict())

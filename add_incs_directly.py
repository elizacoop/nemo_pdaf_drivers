import os
import shutil
import sys
import numpy as np
from netCDF4 import Dataset


def cap_sum_at_one(arr):
    """Ensure sum(arr[:, j, k]) <= 1 by scaling categories proportionally."""
    out = arr.copy()
    sums = out.sum(axis=0)
    mask = sums > 1.0
    out[:, mask] /= sums[mask]
    return out


def read_inc(nc, name):
    """First time record of an increment as a plain array.
    Masked / NaN / inf cells become 0, so the restart value is left unchanged there."""
    return np.ma.filled(np.ma.masked_invalid(nc[name][0]), 0.0)


folder_root = "/epccfs/n01/n01/elicoo/CRISP_NEMO_PDAF/CRISP_NEMO_PDAF_1/nemo_5.0.2/cfgs/exp-build-notop/"

ens_tot = int(sys.argv[3])
restart_folder = sys.argv[1]
restart_string = sys.argv[2]

num_domains = 96
numcats = 6

# cat_fields, ocean_fields and scalar_fields
# --------------------------------------------------------------------
# Variables with an ice category dimension
# --------------------------------------------------------------------

cat_fields = {
        "a_i": {"increment": "bckinseaice", "clip_zero": True, "cap_sum": True, "clip_ten": False},
    "v_i": {"increment": "bckinicevol", "clip_zero": True, "cap_sum": False, "clip_ten": True},
    "v_s": {"increment": "bckinsnvol", "clip_zero": True, "cap_sum": False, "clip_ten": False},
    "t_su": {"increment": "bckinsist", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "a_ip": {"increment": "bckinaip", "clip_zero": True, "cap_sum": True, "clip_ten": False},
    "v_ip": {"increment": "bckinvip", "clip_zero": True, "cap_sum": False, "clip_ten": False},
    "v_il": {"increment": "bckinvil", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_s_l01": {"increment": "bckines1", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_s_l02": {"increment": "bckines2", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_s_l03": {"increment": "bckines3", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_i_l01": {"increment": "bckinei1", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_i_l02": {"increment": "bckinei2", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_i_l03": {"increment": "bckinei3", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_i_l04": {"increment": "bckinei4", "clip_zero": False, "cap_sum": False, "clip_ten": False},
    "e_i_l05": {"increment": "bckinei5", "clip_zero": False, "cap_sum": False, "clip_ten": False},

}

ocean_fields = {
    "sn": {"increment": "bckinsn", "clip_zero": False, "cap_sum": False},
    "tn": {"increment": "bckintn", "clip_zero": False, "cap_sum": False},
}

# --------------------------------------------------------------------
# Variables without an ice category or lev dimension
# --------------------------------------------------------------------

scalar_fields = {
    "u_ice": {"increment": "bckinuice", "clip_zero": False},
    "v_ice": {"increment": "bckinvice", "clip_zero": False},
}


if __name__ == "__main__":

    print("Starting")

    for ens_number in range(1, ens_tot + 1):
        print(f"Ensemble {ens_number}")

        folder = folder_root + f"ens{ens_number}/{restart_folder}/"

        for dom in range(num_domains):

            inc_path = folder_root + f"ens{ens_number}/assim_background_increments_{dom:04d}.nc"

            restart       = folder + f"{restart_string}_{dom:04d}.nc"
            restart_pre   = folder + f"{restart_string}_pre_{dom:04d}.nc"
            ocean_string  = restart_string.replace("ice_", "")
            restart_ocean     = folder + f"{ocean_string}_{dom:04d}.nc"
            restart_ocean_pre = folder + f"{ocean_string}_pre_{dom:04d}.nc"

            # Backups. Refuse to continue if they exist: the restart has probably
            # been updated already, and a second run would add the increment twice.
            #WILL THIS CAUSE problems for reSTARTing? Think about this......
            for src, dst in ((restart, restart_pre), (restart_ocean, restart_ocean_pre)):
                if os.path.exists(dst):
                    raise RuntimeError(f"{dst} already exists - increment may already be applied")
                shutil.copy(src, dst)

            with Dataset(inc_path, "r") as inc:

                # ---------------- ice restart ----------------
                with Dataset(restart, "r+") as rst:
                    rst.set_auto_mask(False)    # raw stored values, no fill-value masking

                    for var, info in cat_fields.items():
                        incr = np.stack([
                            read_inc(inc, f"{info['increment']}_cat_{c}")
                            for c in range(1, numcats + 1)
                        ])
                        analysis = rst[var][0] + incr
                        if info["clip_zero"]:
                            analysis = np.maximum(analysis, 0.0)
                        if info["clip_ten"]:
                            analysis = np.minumum(analysis, 10.0)

                        if info["cap_sum"]:
                            analysis = cap_sum_at_one(analysis)
                        rst[var][0] = analysis

                    for var, info in scalar_fields.items():
                        analysis = rst[var][0] + read_inc(inc, info["increment"])
                        if info["clip_zero"]:
                            analysis = np.maximum(analysis, 0.0)
                        rst[var][0] = analysis

                # ---------------- ocean restart ----------------
                with Dataset(restart_ocean, "r+") as rst:
                    rst.set_auto_mask(False)

                    for var, info in ocean_fields.items():
                        analysis = rst[var][0] + read_inc(inc, info["increment"])
                        if info["clip_zero"]:
                            analysis = np.maximum(analysis, 0.0)
                        rst[var][0] = analysis

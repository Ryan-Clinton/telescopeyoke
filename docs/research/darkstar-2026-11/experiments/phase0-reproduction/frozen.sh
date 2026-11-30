# Run on the desktop: freeze the 15 failures' and two passes' inputs, then 1.24.8 and 2.1.1 on the same files.
cd ~/telescopeyoke-laptop/freetools/code
export TY_CAMERA=183m TY_NO_WATCH=1 PYTHONWARNINGS=ignore TY_GRAXPERT=$HOME/telescopeyoke-laptop/freetools/dl/graxpert/GraXpert-linux/GraXpert TY_GRAXPERT_LIBS=$(cat ../graxpert_cuda_path) TY_SETIASTRO=$HOME/telescopeyoke-laptop/freetools/sas/bin/cosmicclarity
F=$HOME/telescopeyoke-laptop/freetools
S="AM154-Ha-am AM157-Ha-am AM160-Ha-am AM199-Ha-am AM207-Ha-am AM91-Ha-am AMX433e8cd4-Ha-am AMXd3f8fd26-Ha-am AMXd44b69b1-Ha-am D18-Ha-ds D31-B-ds D31-G-ds D74-Ha-ds D74-OIII-ds D78-Ha-ds IC1848-chain D29-L-ds"
for v in sas sas211; do (cd $F/$v && find lib -path '*setiastro*' -name '*.py' \( -path '*darkstar*' -o -path '*cosmicclarity*' -o -path '*cli*' \) -exec sha256sum {} + | sort -k2) > sources-$v.sha256; done
../../venv/bin/python -W ignore frozen.py freeze $S
../../venv/bin/python -W ignore frozen.py run v1248 $F/sas/bin/cosmicclarity $S
../../venv/bin/python -W ignore frozen.py run v211 $F/sas211/bin/cosmicclarity $S

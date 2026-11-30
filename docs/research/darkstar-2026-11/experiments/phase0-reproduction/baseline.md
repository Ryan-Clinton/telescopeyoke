# Phase 0 baseline (from the kept scores, nothing rerun)

Fail: Dark Star's own output leaves more than 10 points more of a star's light than our removal,
for all stars or the worst tenth. Run by `baseline.py`.

| Input type | Stacks | Failed | Targets | Failed targets |
|---|---|---|---|---|
| colour camera, broadband channel | 32 | 2 | 8 | M101 |
| colour camera, dual-band channel | 21 | 4 | 9 | M42, NGC 7822, Tarantula |
| mono narrowband master | 20 | 9 | 16 | Eta Carinae, Heart, IC 1318, NGC 6188, NGC 7822, SMC, Sh2-114, Tarantula |
| owner's 183 camera | 15 | 0 | 15 | none |

| Stack | Target | Type | Ours: all, worst tenth | Dark Star alone | Blended | Line kept (alone, blended) | Fails alone | Fails blended | Additive same |
|---|---|---|---|---|---|---|---|---|---|
| D28-B-ds | D28 field (galaxies, not named) | colour camera, broadband channel | 3.4%, 14.2% | 0.2%, 1.2% | -0.0%, 1.2% | 11.3%, 102.6% | no | no |  |
| D28-G-ds | D28 field (galaxies, not named) | colour camera, broadband channel | 3.2%, 14.5% | 0.7%, 1.6% | 0.4%, 1.6% | 3.9%, 93.7% | no | no |  |
| D28-L-ds | D28 field (galaxies, not named) | colour camera, broadband channel | 3.0%, 15.3% | 0.6%, 1.5% | 0.4%, 1.5% | 3.1%, 93.1% | no | no |  |
| D28-R-ds | D28 field (galaxies, not named) | colour camera, broadband channel | 2.8%, 14.0% | 0.6%, 1.7% | 0.3%, 1.7% | 8.4%, 92.5% | no | no |  |
| D29-B-ds | D29 field (a planetary nebula, not named) | colour camera, broadband channel | 1.3%, 2.3% | 0.5%, 1.5% | 0.5%, 1.6% | 71.7%, 99.5% | no | no |  |
| D29-G-ds | D29 field (a planetary nebula, not named) | colour camera, broadband channel | 1.5%, 3.8% | 0.5%, 1.7% | 0.5%, 1.7% | 73.5%, 101.8% | no | no |  |
| D29-L-ds | D29 field (a planetary nebula, not named) | colour camera, broadband channel | 1.5%, 4.3% | 0.3%, 1.4% | 0.3%, 1.4% | 82.5%, 101.3% | no | no |  |
| D29-R-ds | D29 field (a planetary nebula, not named) | colour camera, broadband channel | 1.6%, 4.8% | 0.4%, 1.7% | 0.4%, 1.7% | 70.8%, 100.5% | no | no |  |
| D31-B-ds | M101 | colour camera, broadband channel | 0.9%, 17.4% | 1.4%, 30.5% | 1.5%, 64.6% | 50.4%, 101.2% | **yes** | yes |  |
| D31-G-ds | M101 | colour camera, broadband channel | 0.8%, 13.9% | 1.4%, 28.9% | 1.5%, 54.6% | 48.3%, 101.3% | **yes** | yes |  |
| D31-L-ds | M101 | colour camera, broadband channel | 0.8%, 12.9% | 1.3%, 19.1% | 1.4%, 39.8% | 49.1%, 101.4% | no | yes |  |
| D31-R-ds | M101 | colour camera, broadband channel | 1.0%, 10.6% | 0.0%, 6.0% | 0.0%, 5.9% | 61.6%, 100.9% | no | no |  |
| D40-B-ds | North America | colour camera, broadband channel | 0.5%, 1.3% | -0.4%, 0.8% | -0.5%, 0.9% | 67.3%, 103.9% | no | no |  |
| D40-G-ds | North America | colour camera, broadband channel | 0.4%, 1.0% | -0.5%, 1.1% | -0.5%, 1.3% | 69.6%, 103.3% | no | no |  |
| D40-L-ds | North America | colour camera, broadband channel | 0.4%, 1.0% | -0.2%, 1.3% | -0.3%, 1.3% | 69.3%, 104.3% | no | no |  |
| D40-R-ds | North America | colour camera, broadband channel | 0.7%, 1.9% | -0.2%, 1.4% | -0.3%, 1.4% | 77.1%, 103.2% | no | no |  |
| D44-B-ds | M42 | colour camera, broadband channel | 0.6%, 1.4% | 0.6%, 1.8% | 0.6%, 1.9% | 46.2%, 97.7% | no | no |  |
| D44-G-ds | M42 | colour camera, broadband channel | 0.5%, 1.4% | 0.3%, 1.6% | 0.3%, 1.7% | 51.0%, 98.2% | no | no |  |
| D44-L-ds | M42 | colour camera, broadband channel | 0.5%, 1.8% | 0.3%, 1.8% | 0.2%, 1.8% | 33.8%, 97.0% | no | no |  |
| D44-R-ds | M42 | colour camera, broadband channel | 0.7%, 1.8% | 0.3%, 1.4% | 0.3%, 1.6% | 59.2%, 98.8% | no | no |  |
| D56-B-ds | Crescent and Sadr | colour camera, broadband channel | 2.3%, 5.7% | -0.2%, 1.5% | 0.0%, 1.9% | 63.5%, 84.1% | no | no |  |
| D56-G-ds | Crescent and Sadr | colour camera, broadband channel | 2.2%, 5.5% | 1.0%, 2.5% | 1.0%, 2.7% | 82.9%, 87.1% | no | no |  |
| D56-L-ds | Crescent and Sadr | colour camera, broadband channel | 2.2%, 5.8% | 0.8%, 2.8% | 1.4%, 3.4% | 66.0%, 86.6% | no | no |  |
| D56-R-ds | Crescent and Sadr | colour camera, broadband channel | 2.2%, 5.3% | 0.8%, 3.0% | 1.3%, 3.3% | 70.9%, 88.1% | no | no |  |
| D57-B-ds | M81/M82 | colour camera, broadband channel | 1.1%, 2.8% | -0.4%, 2.3% | -0.3%, 2.4% | 32.6%, 101.1% | no | no |  |
| D57-G-ds | M81/M82 | colour camera, broadband channel | 0.5%, 1.3% | -0.6%, 2.8% | -0.6%, 2.8% | 31.3%, 101.7% | no | no |  |
| D57-L-ds | M81/M82 | colour camera, broadband channel | 0.6%, 1.5% | -0.6%, 2.7% | -0.6%, 2.8% | 30.9%, 101.4% | no | no |  |
| D57-R-ds | M81/M82 | colour camera, broadband channel | 0.8%, 2.2% | 0.2%, 2.6% | 0.4%, 2.7% | 43.2%, 101.4% | no | no |  |
| D72-B-ds | Rosette | colour camera, broadband channel | 0.3%, 0.5% | -1.1%, 1.2% | -1.0%, 1.4% | 32.7%, 91.9% | no | no |  |
| D72-G-ds | Rosette | colour camera, broadband channel | 0.3%, 0.6% | -0.9%, 1.4% | -0.9%, 1.5% | 32.3%, 98.9% | no | no |  |
| D72-L-ds | Rosette | colour camera, broadband channel | 0.3%, 0.6% | -1.1%, 1.2% | -1.0%, 1.3% | 32.2%, 99.2% | no | no |  |
| D72-R-ds | Rosette | colour camera, broadband channel | 0.4%, 0.8% | -1.0%, 1.0% | -1.0%, 1.0% | 32.9%, 100.1% | no | no |  |
| D07-Ha-ds | D07 field (not named) | colour camera, dual-band channel | 3.8%, 11.7% | 0.5%, 1.8% | 0.3%, 1.5% | 81.6%, 97.2% | no | no |  |
| D07-OIII-ds | D07 field (not named) | colour camera, dual-band channel | 3.4%, 10.3% | 0.2%, 1.1% | 0.0%, 1.2% | 90.9%, 97.2% | no | no |  |
| D18-Ha-ds | NGC 7822 | colour camera, dual-band channel | 0.8%, 28.6% | -0.3%, 100.7% | -0.4%, 100.0% | 33.2%, 100.4% | **yes** | yes |  |
| D18-OIII-ds | NGC 7822 | colour camera, dual-band channel | 1.3%, 3.6% | 0.2%, 2.5% | 0.1%, 2.6% | 99.2%, 100.1% | no | no |  |
| D37-Ha-ds | Sh2-124 | colour camera, dual-band channel | 2.4%, 6.8% | 1.6%, 3.9% | 1.3%, 3.7% | 57.8%, 70.8% | no | no |  |
| D37-OIII-ds | Sh2-124 | colour camera, dual-band channel | 3.3%, 8.5% | 2.1%, 5.2% | 2.0%, 4.9% | 62.9%, 73.1% | no | no |  |
| D41-Ha-ds | Monkey Head | colour camera, dual-band channel | 1.5%, 3.0% | 0.2%, 1.0% | 0.1%, 0.9% | 99.5%, 103.8% | no | no |  |
| D41-OIII-ds | Monkey Head | colour camera, dual-band channel | 1.4%, 3.0% | 0.2%, 0.7% | 0.1%, 0.6% | 100.2%, 103.5% | no | no |  |
| D41-SII-ds | Monkey Head | colour camera, dual-band channel | 1.8%, 5.2% | 0.2%, 1.5% | 0.0%, 1.3% | 98.7%, 97.0% | no | no |  |
| D43-Ha-ds | Running Chicken | colour camera, dual-band channel | 1.5%, 9.0% | 0.9%, 4.2% | 0.9%, 5.3% | 63.5%, 99.9% | no | no |  |
| D43-OIII-ds | Running Chicken | colour camera, dual-band channel | 2.3%, 7.4% | 1.5%, 3.9% | 1.5%, 4.2% | 63.0%, 80.2% | no | no |  |
| D49-B-ds | California | colour camera, dual-band channel | 1.1%, 2.8% | 0.1%, 0.9% | 0.1%, 1.0% | 86.0%, 100.6% | no | no |  |
| D49-G-ds | California | colour camera, dual-band channel | 0.9%, 2.1% | 0.2%, 1.0% | 0.2%, 1.0% | 94.0%, 100.9% | no | no |  |
| D49-L-ds | California | colour camera, dual-band channel | 0.7%, 1.9% | -0.0%, 1.0% | -0.1%, 1.0% | 95.1%, 99.7% | no | no |  |
| D49-R-ds | California | colour camera, dual-band channel | 0.7%, 3.1% | -0.0%, 2.8% | -0.0%, 2.8% | 47.6%, 100.8% | no | no |  |
| D65-Ha-ds | Elephant's Trunk | colour camera, dual-band channel | 2.0%, 4.8% | 0.2%, 1.4% | -0.1%, 1.3% | 95.4%, 97.1% | no | no |  |
| D65-OIII-ds | Elephant's Trunk | colour camera, dual-band channel | 3.6%, 11.5% | 1.1%, 3.7% | 0.8%, 3.4% | 43.4%, 96.2% | no | no |  |
| D74-Ha-ds | Tarantula | colour camera, dual-band channel | 28.3%, 73.7% | 94.3%, 106.3% | 100.0%, 101.2% | 60.6%, 99.6% | **yes** | yes |  |
| D74-OIII-ds | Tarantula | colour camera, dual-band channel | 9.6%, 63.2% | 12.8%, 106.6% | 13.9%, 101.1% | 61.6%, 99.2% | **yes** | yes |  |
| D78-Ha-ds | M42 | colour camera, dual-band channel | 0.7%, 23.6% | 0.3%, 98.0% | 0.2%, 100.0% | 60.4%, 101.3% | **yes** | yes |  |
| D78-OIII-ds | M42 | colour camera, dual-band channel | 1.0%, 4.1% | 0.7%, 4.4% | 0.7%, 4.4% | 81.1%, 102.7% | no | no |  |
| AM152-Ha-am | LMC | mono narrowband master | 0.6%, 8.3% | -0.4%, 15.5% | -0.3%, 20.2% | 42.4%, 99.2% | no | yes |  |
| AM154-Ha-am | Eta Carinae | mono narrowband master | 1.3%, 39.3% | 1.3%, 105.3% | 0.9%, 100.0% | 115.4%, 101.7% | **yes** | yes |  |
| AM157-Ha-am | IC 1318 | mono narrowband master | 1.7%, 56.5% | 2.4%, 105.0% | 2.3%, 101.4% | 46.6%, 102.1% | **yes** | yes |  |
| AM160-Ha-am | SMC | mono narrowband master | 0.6%, 17.7% | 0.2%, 73.4% | 0.1%, 85.5% | 91.0%, 106.1% | **yes** | yes |  |
| AM161-OIII-am | Sh2-308 | mono narrowband master | 1.6%, 4.2% | 0.6%, 1.8% | 1.0%, 2.2% | 90.9%, 92.1% | no | no |  |
| AM199-Ha-am | NGC 7822 | mono narrowband master | 1.3%, 50.7% | 1.6%, 102.0% | 1.5%, 100.0% | 57.3%, 99.7% | **yes** | yes |  |
| AM203-Ha-am | Sh2-101 | mono narrowband master | 0.9%, 4.5% | 1.0%, 6.5% | 0.8%, 7.2% | 63.8%, 88.2% | no | no |  |
| AM207-Ha-am | Sh2-114 | mono narrowband master | 2.2%, 17.9% | 1.2%, 72.0% | 1.0%, 78.3% | 87.5%, 91.1% | **yes** | yes |  |
| AM229-Ha-am | Sh2-133 | mono narrowband master | 1.7%, 4.0% | 1.3%, 3.6% | 1.1%, 3.4% | 53.6%, 76.4% | no | no |  |
| AM91-Ha-am | Heart | mono narrowband master | 0.8%, 28.5% | 0.3%, 101.2% | 0.2%, 100.0% | 66.0%, 99.1% | **yes** | yes |  |
| AMX06c7c9ab-Ha-am | IC 2944 | mono narrowband master | 1.2%, 5.5% | 1.2%, 5.8% | 1.1%, 7.9% | 72.9%, 85.7% | no | no |  |
| AMX0aa3face-Ha-am | NGC 6188 | mono narrowband master | 0.8%, 4.4% | 1.0%, 5.9% | 0.9%, 6.7% | 95.1%, 90.9% | no | no |  |
| AMX1d91df12-Ha-am | NGC 6188 | mono narrowband master | 1.0%, 4.8% | 1.0%, 6.7% | 0.9%, 6.7% | 93.8%, 88.3% | no | no |  |
| AMX433e8cd4-Ha-am | Tarantula | mono narrowband master | 6.3%, 39.8% | 25.8%, 112.9% | 25.8%, 101.2% | 118.2%, 101.7% | **yes** | yes |  |
| AMX7ccb9110-Ha-am | NGC 6164 | mono narrowband master | 0.9%, 2.5% | 0.7%, 3.3% | 0.8%, 3.4% | 50.6%, 105.2% | no | no |  |
| AMX7da80fdf-OIII-am | NGC 6164 | mono narrowband master | 0.7%, 2.5% | 0.5%, 4.7% | 0.6%, 5.1% | 34.4%, 101.7% | no | no |  |
| AMX933b6ee7-Ha-am | Sh2-173 | mono narrowband master | 0.9%, 2.8% | 0.4%, 1.9% | 0.2%, 1.5% | 62.3%, 105.2% | no | no |  |
| AMXd3f8fd26-Ha-am | Eta Carinae | mono narrowband master | 2.0%, 41.1% | 2.0%, 107.9% | 2.0%, 100.6% | 102.4%, 105.9% | **yes** | yes |  |
| AMXd44b69b1-Ha-am | NGC 6188 | mono narrowband master | 1.0%, 27.8% | 0.2%, 92.8% | 0.1%, 100.0% | 24.5%, 99.9% | **yes** | yes |  |
| AMXebebcf00-Ha-am | Dark Wolf | mono narrowband master | 1.3%, 3.6% | 0.4%, 2.4% | 0.3%, 2.2% | 41.4%, 88.7% | no | no |  |
| IC1848-chain | IC1848 | owner's 183 camera | 2.3%, 4.6% | 0.3%, 2.7% | 0.5%, 4.1% | 44.4%, 101.1% | no | no | True |
| IC405x-chain | IC405x | owner's 183 camera | 3.3%, 9.2% | -0.4%, 1.1% | -0.4%, 1.3% | 45.5%, 102.0% | no | no | True |
| M1-chain | M1 | owner's 183 camera | 1.4%, 2.9% | -0.3%, 0.8% | -0.1%, 1.1% | 62.9%, 101.2% | no | no | True |
| M27-chain | M27 | owner's 183 camera | 2.6%, 5.0% | -1.2%, 3.1% | -0.5%, 4.3% | 24.7%, 93.5% | no | no | True |
| M31P2-v5 | M31P2 | owner's 183 camera | 1.1%, 2.4% | -0.0%, 1.5% | 0.1%, 1.6% | 63.4%, 98.6% | no | no |  |
| M31P7-v5 | M31P7 | owner's 183 camera | 1.1%, 2.2% | -0.8%, 0.8% | -0.7%, 0.9% | 69.8%, 99.5% | no | no |  |
| M31x-chain | M31x | owner's 183 camera | 2.1%, 9.3% | 0.9%, 3.0% | 1.0%, 3.1% | 64.2%, 101.2% | no | no | True |
| M33d-v5 | M33d | owner's 183 camera | 2.5%, 9.8% | -0.7%, 1.2% | -0.6%, 1.2% | 26.5%, 100.9% | no | no |  |
| M34-v4 | M34 | owner's 183 camera | 3.1%, 5.4% | 0.0%, 0.9% | 0.1%, 1.3% | 0.7%, 89.2% | no | no | True |
| M37-v4 | M37 | owner's 183 camera | 1.8%, 5.2% | -0.3%, 0.6% | -0.3%, 0.9% | 61.9%, 77.1% | no | no | True |
| M45-v4 | M45 | owner's 183 camera | 1.3%, 3.5% | 0.1%, 1.4% | 0.1%, 1.5% | 45.8%, 99.7% | no | no | True |
| NGC3310-v5 | NGC3310 | owner's 183 camera | 1.0%, 7.6% | 1.1%, 3.6% | 1.2%, 3.7% | 70.2%, 101.4% | no | no |  |
| NGC7000-v4 | NGC7000 | owner's 183 camera | 1.4%, 3.1% | -0.2%, 0.9% | -0.0%, 1.2% | 51.6%, 102.2% | no | no | True |
| NGC7331-v4 | NGC7331 | owner's 183 camera | 1.1%, 2.5% | -0.5%, 1.1% | -0.3%, 1.4% | 44.0%, 99.4% | no | no | True |
| SN2026sqf-v5 | SN2026sqf | owner's 183 camera | 1.4%, 7.4% | 1.4%, 4.2% | 1.4%, 4.3% | 58.4%, 102.0% | no | no |  |

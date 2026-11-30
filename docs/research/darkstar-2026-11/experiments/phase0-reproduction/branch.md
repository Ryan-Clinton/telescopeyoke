# Phase 0: Dark Star's stretch decision and the input's statistics

From `branch.json` (the exact input Dark Star was given: GraXpert's denoise, then the asinh stretch)
and `baseline.json`. Run by `branch_summary.py`. Cuts chosen after seeing the data: descriptive only.

| Split | Fail below | Fail at or above |
|---|---|---|
| input median minus min at 0.125 | 13 of 60 | 2 of 28 |
| input min at 0.045 | 5 of 70 | 10 of 18 |
| input median at 0.13 | 6 of 44 | 9 of 44 |

By target: 11 targets have a stack with input minimum 0.045 or more; 7 of them fail somewhere. 3 failing targets have none.

| Stack | Target | Type | Min | Median | Median minus min | Dark Star stretched | Uncovered | Dark Star alone |
|---|---|---|---|---|---|---|---|---|
| AM157-Ha-am | IC 1318 | mono narrowband master | 0.080 | 0.137 | 0.0567 | yes | 0.00% | **fails** |
| AMX933b6ee7-Ha-am | Sh2-173 | mono narrowband master | 0.050 | 0.111 | 0.0610 | yes | 0.00% | passes |
| AMX06c7c9ab-Ha-am | IC 2944 | mono narrowband master | 0.057 | 0.125 | 0.0679 | yes | 0.00% | passes |
| D74-Ha-ds | Tarantula | colour camera, dual-band channel | 0.064 | 0.135 | 0.0709 | yes | 0.00% | **fails** |
| D78-Ha-ds | M42 | colour camera, dual-band channel | 0.020 | 0.092 | 0.0717 | yes | 0.00% | **fails** |
| AM207-Ha-am | Sh2-114 | mono narrowband master | 0.028 | 0.100 | 0.0717 | yes | 0.00% | **fails** |
| AMX433e8cd4-Ha-am | Tarantula | mono narrowband master | 0.062 | 0.134 | 0.0722 | yes | 0.00% | **fails** |
| AM199-Ha-am | NGC 7822 | mono narrowband master | 0.080 | 0.154 | 0.0738 | yes | 0.00% | **fails** |
| D74-OIII-ds | Tarantula | colour camera, dual-band channel | 0.051 | 0.127 | 0.0759 | yes | 0.00% | **fails** |
| AM203-Ha-am | Sh2-101 | mono narrowband master | 0.044 | 0.121 | 0.0772 | yes | 0.00% | passes |
| AM154-Ha-am | Eta Carinae | mono narrowband master | 0.069 | 0.146 | 0.0774 | yes | 0.00% | **fails** |
| D41-OIII-ds | Monkey Head | colour camera, dual-band channel | 0.024 | 0.103 | 0.0787 | yes | 0.00% | passes |
| AM91-Ha-am | Heart | mono narrowband master | 0.067 | 0.146 | 0.0788 | yes | 0.00% | **fails** |
| AMX0aa3face-Ha-am | NGC 6188 | mono narrowband master | 0.057 | 0.136 | 0.0790 | yes | 0.00% | passes |
| AMX1d91df12-Ha-am | NGC 6188 | mono narrowband master | 0.057 | 0.137 | 0.0796 | yes | 0.00% | passes |
| AM161-OIII-am | Sh2-308 | mono narrowband master | 0.043 | 0.125 | 0.0819 | yes | 0.00% | passes |
| D49-R-ds | California | colour camera, dual-band channel | 0.057 | 0.139 | 0.0827 | yes | 0.00% | passes |
| D41-SII-ds | Monkey Head | colour camera, dual-band channel | 0.020 | 0.103 | 0.0829 | yes | 0.00% | passes |
| D78-OIII-ds | M42 | colour camera, dual-band channel | 0.002 | 0.089 | 0.0871 | yes | 0.00% | passes |
| D41-Ha-ds | Monkey Head | colour camera, dual-band channel | 0.020 | 0.108 | 0.0877 | yes | 0.00% | passes |
| AMXd3f8fd26-Ha-am | Eta Carinae | mono narrowband master | 0.059 | 0.149 | 0.0904 | yes | 0.00% | **fails** |
| D29-L-ds | planetary nebula | colour camera, broadband channel | 0.018 | 0.112 | 0.0937 | yes | 0.00% | passes |
| AM229-Ha-am | Sh2-133 | mono narrowband master | 0.000 | 0.095 | 0.0949 | yes | 0.00% | passes |
| D49-L-ds | California | colour camera, dual-band channel | 0.036 | 0.131 | 0.0950 | yes | 0.00% | passes |
| D44-L-ds | M42 | colour camera, broadband channel | 0.035 | 0.131 | 0.0958 | yes | 0.00% | passes |
| AMXebebcf00-Ha-am | Dark Wolf | mono narrowband master | 0.022 | 0.121 | 0.0997 | yes | 0.00% | passes |
| D29-B-ds | planetary nebula | colour camera, broadband channel | 0.024 | 0.125 | 0.1005 | yes | 0.00% | passes |
| D37-OIII-ds | Sh2-124 | colour camera, dual-band channel | 0.000 | 0.101 | 0.1009 | yes | 0.00% | passes |
| D18-OIII-ds | NGC 7822 | colour camera, dual-band channel | 0.000 | 0.101 | 0.1010 | yes | 0.00% | passes |
| D44-R-ds | M42 | colour camera, broadband channel | 0.021 | 0.126 | 0.1057 | yes | 0.00% | passes |
| D40-L-ds | North America | colour camera, broadband channel | 0.052 | 0.159 | 0.1075 | yes | 0.00% | passes |
| D44-G-ds | M42 | colour camera, broadband channel | 0.025 | 0.133 | 0.1079 | yes | 0.00% | passes |
| D49-G-ds | California | colour camera, dual-band channel | 0.021 | 0.129 | 0.1081 | yes | 0.00% | passes |
| D07-OIII-ds | unnoted | colour camera, dual-band channel | 0.000 | 0.108 | 0.1081 | yes | 0.00% | passes |
| D40-G-ds | North America | colour camera, broadband channel | 0.053 | 0.161 | 0.1085 | yes | 0.00% | passes |
| D43-OIII-ds | Running Chicken | colour camera, dual-band channel | 0.000 | 0.109 | 0.1090 | yes | 5.97% | passes |
| D44-B-ds | M42 | colour camera, broadband channel | 0.028 | 0.137 | 0.1095 | yes | 0.00% | passes |
| D49-B-ds | California | colour camera, dual-band channel | 0.020 | 0.129 | 0.1097 | yes | 0.00% | passes |
| M45-v4 | M45 | owner's 183 camera | 0.000 | 0.110 | 0.1101 | yes | 0.00% | passes |
| D28-B-ds | galaxies | colour camera, broadband channel | 0.001 | 0.112 | 0.1107 | yes | 0.09% | passes |
| AM160-Ha-am | SMC | mono narrowband master | 0.048 | 0.159 | 0.1107 | yes | 0.00% | **fails** |
| D37-Ha-ds | Sh2-124 | colour camera, dual-band channel | 0.000 | 0.111 | 0.1109 | yes | 0.00% | passes |
| AMXd44b69b1-Ha-am | NGC 6188 | mono narrowband master | 0.050 | 0.162 | 0.1119 | yes | 0.00% | **fails** |
| D07-Ha-ds | unnoted | colour camera, dual-band channel | 0.000 | 0.112 | 0.1120 | yes | 0.00% | passes |
| D40-B-ds | North America | colour camera, broadband channel | 0.047 | 0.160 | 0.1123 | yes | 0.00% | passes |
| D29-G-ds | planetary nebula | colour camera, broadband channel | 0.000 | 0.113 | 0.1131 | yes | 0.00% | passes |
| D28-L-ds | galaxies | colour camera, broadband channel | 0.000 | 0.113 | 0.1135 | yes | 0.00% | passes |
| D28-G-ds | galaxies | colour camera, broadband channel | 0.000 | 0.114 | 0.1136 | yes | 0.01% | passes |
| M37-v4 | M37 | owner's 183 camera | 0.016 | 0.130 | 0.1138 | yes | 0.00% | passes |
| D65-Ha-ds | Elephant's Trunk | colour camera, dual-band channel | 0.000 | 0.114 | 0.1142 | yes | 0.01% | passes |
| D29-R-ds | planetary nebula | colour camera, broadband channel | 0.000 | 0.115 | 0.1148 | yes | 0.00% | passes |
| D28-R-ds | galaxies | colour camera, broadband channel | 0.000 | 0.116 | 0.1155 | yes | 0.02% | passes |
| D56-B-ds | Crescent and Sadr | colour camera, broadband channel | 0.000 | 0.118 | 0.1177 | yes | 0.00% | passes |
| D18-Ha-ds | NGC 7822 | colour camera, dual-band channel | 0.005 | 0.125 | 0.1197 | yes | 0.00% | **fails** |
| D40-R-ds | North America | colour camera, broadband channel | 0.037 | 0.158 | 0.1204 | yes | 0.00% | passes |
| D65-OIII-ds | Elephant's Trunk | colour camera, dual-band channel | 0.000 | 0.122 | 0.1224 | yes | 0.00% | passes |
| M34-v4 | M34 | owner's 183 camera | 0.013 | 0.137 | 0.1233 | yes | 0.00% | passes |
| D31-R-ds | M101 | colour camera, broadband channel | 0.000 | 0.124 | 0.1235 | yes | 0.00% | passes |
| D43-Ha-ds | Running Chicken | colour camera, dual-band channel | 0.000 | 0.124 | 0.1235 | yes | 5.97% | passes |
| D56-G-ds | Crescent and Sadr | colour camera, broadband channel | 0.000 | 0.124 | 0.1237 | yes | 0.00% | passes |
| D31-B-ds | M101 | colour camera, broadband channel | 0.000 | 0.126 | 0.1256 | no | 0.00% | **fails** |
| D31-L-ds | M101 | colour camera, broadband channel | 0.000 | 0.126 | 0.1261 | no | 0.00% | passes |
| D56-L-ds | Crescent and Sadr | colour camera, broadband channel | 0.000 | 0.127 | 0.1267 | no | 0.00% | passes |
| SN2026sqf-v5 | SN2026sqf | owner's 183 camera | 0.000 | 0.128 | 0.1285 | no | 0.00% | passes |
| M1-chain | M1 | owner's 183 camera | 0.019 | 0.147 | 0.1285 | no | 0.00% | passes |
| D31-G-ds | M101 | colour camera, broadband channel | 0.000 | 0.129 | 0.1290 | no | 0.00% | **fails** |
| AMX7da80fdf-OIII-am | NGC 6164 | mono narrowband master | 0.000 | 0.133 | 0.1331 | no | 0.00% | passes |
| M27-chain | M27 | owner's 183 camera | 0.000 | 0.134 | 0.1341 | no | 0.00% | passes |
| NGC7000-v4 | NGC7000 | owner's 183 camera | 0.000 | 0.135 | 0.1348 | no | 0.00% | passes |
| D56-R-ds | Crescent and Sadr | colour camera, broadband channel | 0.000 | 0.135 | 0.1349 | no | 0.00% | passes |
| AMX7ccb9110-Ha-am | NGC 6164 | mono narrowband master | 0.000 | 0.143 | 0.1430 | no | 0.00% | passes |
| NGC7331-v4 | NGC7331 | owner's 183 camera | 0.000 | 0.146 | 0.1462 | no | 0.00% | passes |
| NGC3310-v5 | NGC3310 | owner's 183 camera | 0.000 | 0.150 | 0.1496 | no | 0.00% | passes |
| M31P7-v5 | M31P7 | owner's 183 camera | 0.000 | 0.155 | 0.1545 | no | 0.00% | passes |
| M31P2-v5 | M31P2 | owner's 183 camera | 0.000 | 0.160 | 0.1596 | no | 0.00% | passes |
| IC1848-chain | IC1848 | owner's 183 camera | 0.000 | 0.164 | 0.1636 | no | 0.00% | passes |
| D72-G-ds | Rosette | colour camera, broadband channel | 0.000 | 0.168 | 0.1678 | no | 0.02% | passes |
| AM152-Ha-am | LMC | mono narrowband master | 0.000 | 0.169 | 0.1691 | no | 0.00% | passes |
| D57-G-ds | M81/M82 | colour camera, broadband channel | 0.000 | 0.177 | 0.1768 | no | 0.00% | passes |
| D72-L-ds | Rosette | colour camera, broadband channel | 0.000 | 0.178 | 0.1776 | no | 0.02% | passes |
| D72-B-ds | Rosette | colour camera, broadband channel | 0.000 | 0.183 | 0.1829 | no | 0.02% | passes |
| D57-L-ds | M81/M82 | colour camera, broadband channel | 0.000 | 0.184 | 0.1840 | no | 0.00% | passes |
| D72-R-ds | Rosette | colour camera, broadband channel | 0.000 | 0.184 | 0.1844 | no | 0.02% | passes |
| D57-B-ds | M81/M82 | colour camera, broadband channel | 0.000 | 0.187 | 0.1873 | no | 0.01% | passes |
| D57-R-ds | M81/M82 | colour camera, broadband channel | 0.000 | 0.195 | 0.1955 | no | 0.01% | passes |
| M31x-chain | M31x | owner's 183 camera | 0.000 | 0.198 | 0.1983 | no | 0.00% | passes |
| IC405x-chain | IC405x | owner's 183 camera | 0.000 | 0.215 | 0.2154 | no | 0.00% | passes |
| M33d-v5 | M33d | owner's 183 camera | 0.000 | 0.283 | 0.2830 | no | 0.00% | passes |

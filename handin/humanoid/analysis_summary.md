# Kuavo Humanoid Log Analysis

## Run Overview

| Run | Status | Observed Duration | Controller | MuJoCo | Physics | Rosbag | Required Process Died |
| --- | --- | --- | --- | --- | --- | --- | --- |
| run1 | partial/fail | 149s | yes | yes | yes | yes | yes |
| run2 | pass | 136s | yes | yes | yes | yes | no |
| run3 | pass | 70s | yes | yes | yes | yes | no |

## Warning And Error Counts

| Run | Warnings | Errors | Fatal | WBC Cycle Overruns | Update Rate Warnings | CPU Temp Warnings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| run1 | 413 | 2 | 0 | 2 | 29 | 346 |
| run2 | 416 | 3 | 0 | 3 | 24 | 360 |
| run3 | 125 | 1 | 0 | 1 | 5 | 90 |

## Resource Peaks

| Run | Snapshots | Resource Span | Max Total CPU | Top CPU | Top MEM |
| --- | ---: | ---: | ---: | --- | --- |
| run1 | 30 | 149s | 1127.6% | nodelet:520.0, humanoid_sqp_mp:364.0, rviz:161.0 | nodelet:11.6, rviz:4.9, humanoid_sqp_mp:2.6 |
| run2 | 26 | 136s | 1162.2% | nodelet:547.0, humanoid_sqp_mp:364.0, rviz:167.0 | nodelet:12.3, rviz:5.0, humanoid_sqp_mp:2.7 |
| run3 | 14 | 70s | 868.7% | nodelet:415.0, humanoid_sqp_mp:239.0, rviz:148.0 | nodelet:11.6, rviz:9.2, humanoid_sqp_mp:2.7 |

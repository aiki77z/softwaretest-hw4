# Webots 机器人仿真测试作业提交说明

本目录为软件测试作业的提交包，包含 Webots 轮式机器人仿真测试工程、测试计划、测试报告、运行截图、性能测试脚本，以及人形机器人拓展测试材料。

## 目录结构

```text
worlds/        Webots 仿真场景文件
controllers/   wb_robot 轮式机器人控制程序
scripts/       性能采样与拓展日志分析脚本
docs/          测试计划、测试报告源文件和拓展说明
humanoid/      人形机器人拓展测试日志和分析结果
测试报告.pdf   最终测试报告
提交说明.md    提交包内容说明
```

## Webots 主测试工程

主场景文件为：

```text
worlds/hw4_robot_test_scene.wbt
```

该场景基于 Webots R2025a 构建，测试主体为四轮 wb_robot。场景中包含封闭边界、起点标记、终点标记、中心障碍物、通道墙、红色目标块和蓝色目标块，可支持移动控制、转向控制、障碍物避让、距离传感器、GPS/Compass 定位导航、Camera 目标识别等功能测试。

主控制器文件为：

```text
controllers/four_wheels_collision_avoidance/four_wheels_collision_avoidance.py
```

控制器实现了传感器初始化、距离传感器基线校准、路径点导航、避障恢复、目标到达判定、摄像头颜色识别，以及运行日志写入。

## 运行方式

在 Webots 中打开主场景：

```text
worlds/hw4_robot_test_scene.wbt
```

也可以使用命令行批量运行：

```powershell
webots --mode=fast --batch --no-rendering --stdout --stderr worlds/hw4_robot_test_scene.wbt
```

运行后控制器会尝试生成运行日志：

```text
test_data/runtime_log.csv
``

## 性能测试材料

资源采样脚本为：

```text
scripts/measure_webots_resources.ps1
```

该脚本用于采样 Webots 和 Python 控制器进程的 CPU、内存等资源占用情况，可配合多次运行结果分析执行时间、成功率、稳定性和资源消耗。

## 人形机器人拓展材料

人形机器人拓展测试材料位于：

```text
humanoid/
```

其中包含 kuavo MuJoCo 仿真运行日志、资源快照、运行截图和分析摘要。拓展日志分析脚本为：

```text
scripts/analyze_humanoid_logs.py
```

## 文档材料

主要文档包括：

```text
docs/测试计划.md
docs/测试报告.md
docs/kuavo_humanoid_extension_notes.md
测试报告.pdf
```

其中 `测试报告.pdf` 为最终提交报告，Markdown 文件用于保留报告和计划的源内容，便于检查测试设计、测试任务、性能分析和小组贡献说明。

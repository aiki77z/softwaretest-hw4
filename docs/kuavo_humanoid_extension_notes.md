# kuavo 人形机器人拓展测试记录

## 1. 目的

本文件用于保存 Webots 基础作业之外的人形机器人仿真拓展内容。参考项目为 kuavo-ros-opensource，目标是在 MuJoCo、Gazebo 或 Isaac Sim 中选择一种环境运行人形机器人仿真示例，并在此基础上设计功能测试和性能测试。

本次选择 MuJoCo 作为优先路线，原因是项目 README 中直接给出了 MuJoCo 启动命令：

```bash
roslaunch humanoid_controllers load_kuavo_mujoco_sim.launch
```

该命令用于启动控制器、MPC、WBC 和 MuJoCo 仿真器。Gazebo 与 Isaac Sim 也有对应 launch 文件，但需要额外编译 `gazebo_sim` 或 `isaac_sim` 包。

## 2. 本机环境检查

检查时间：2026-06-02。

工作目录：`D:\course\softwaretest\hw4`。

| 检查项 | 命令 | 结果 |
| --- | --- | --- |
| ROS launch | `Get-Command roslaunch -ErrorAction SilentlyContinue` | 无输出，命令不可用 |
| ROS master | `Get-Command roscore -ErrorAction SilentlyContinue` | 无输出，命令不可用 |
| Gazebo classic | `Get-Command gazebo -ErrorAction SilentlyContinue` | 无输出，命令不可用 |
| Gazebo/gz | `Get-Command gz -ErrorAction SilentlyContinue` | 无输出，命令不可用 |
| MuJoCo Python 包 | `python -c "import importlib.util; print('mujoco', bool(importlib.util.find_spec('mujoco'))); print('rospy', bool(importlib.util.find_spec('rospy')))"` | `mujoco False`，`rospy False` |
| Isaac Sim | `Get-Command isaac-sim -ErrorAction SilentlyContinue` | 无输出，命令不可用 |
| Docker 客户端 | `Get-Command docker -ErrorAction SilentlyContinue` | 找到 `docker.exe` |
| Docker 守护进程 | `docker version` | Client 28.3.2 存在；当前 context 为 `desktop-linux`，连接 `//./pipe/dockerDesktopLinuxEngine` 失败 |

结论：当前 Windows/PowerShell 环境不能直接启动 kuavo 的 ROS launch，也不能通过本机 MuJoCo、Gazebo 或 Isaac Sim 运行仿真。Docker 客户端存在，但 Docker Desktop Linux engine 管道不可连接，因此暂时不能使用 kuavo 项目提供的容器路线补齐依赖。

## 3. 实际完成情况

已实际完成：

- 查阅 kuavo-ros-opensource 的 README，确认 MuJoCo、Gazebo、Isaac Sim 三种仿真入口。
- 选择 MuJoCo 作为拓展仿真主方案。
- 检查当前机器的 ROS、MuJoCo、Gazebo、Isaac Sim 和 Docker 可用性。
- 设计不少于 3 个功能模块的测试任务。
- 设计不少于 2 项性能指标测试。

未实际完成：

- 未能启动 `roslaunch humanoid_controllers load_kuavo_mujoco_sim.launch`。
- 未能打开人形机器人 MuJoCo 仿真窗口。
- 未能观察到真实机器人站立、行走、转向或步态切换行为。
- 未生成真实的 kuavo 仿真运行日志、topic 数据或资源采样 CSV。

## 4. 后续可复跑步骤

若后续切换到 Ubuntu/ROS 或可用 Docker 环境，可按以下步骤补跑：

```bash
git clone https://gitee.com/leju-robot/kuavo-ros-opensource.git
cd kuavo-ros-opensource
export ROBOT_VERSION=45
catkin config -DCMAKE_ASM_COMPILER=/usr/bin/as -DCMAKE_BUILD_TYPE=Release
source installed/setup.bash
catkin build humanoid_controllers
source devel/setup.bash
roslaunch humanoid_controllers load_kuavo_mujoco_sim.launch joystick_type:=sim
```

启动后使用键盘控制窗口观察：

- `C`：切换 stance。
- `R`：切换 walk。
- `T`：切换 trot。
- `WASD`：控制前后左右。
- `IKJL/QE`：控制上下、左右转向。
- `<space>`：清零输入轴。

## 5. 拓展测试任务设计

| 编号 | 功能模块 | 测试任务 | 预期结果 |
| --- | --- | --- | --- |
| H01 | 仿真启动与模型加载 | 启动 MuJoCo launch，检查控制器、MPC、WBC 和仿真器是否正常运行 | 人形机器人模型加载完成，关键节点无异常退出 |
| H02 | 姿态/站立控制 | 发送 start/stance 指令，观察机器人站立姿态 | 躯干稳定直立，脚底接触稳定，关节无持续抖动 |
| H03 | 步态切换 | 依次发送 stance、walk、trot 指令 | gait 状态按输入变化，切换后不摔倒 |
| H04 | 移动控制 | 使用 `WASD` 发送前进、后退、横向移动指令 | 机器人按方向移动，松开按键后速度收敛 |
| H05 | 转向控制 | 使用 `Q/E` 或右摇杆发送 yaw 指令 | 航向角改变，转向过程中保持平衡 |
| H06 | 状态反馈 | 使用 `rostopic list` 和 `rostopic echo` 读取状态数据 | 能读取关节、IMU 或控制状态 topic，用作测试证据 |

## 6. 拓展性能指标设计

| 指标 | 记录方法 | 分析方式 |
| --- | --- | --- |
| 启动耗时 | 记录 launch 开始到控制器 ready 的墙钟时间 | 判断启动是否稳定，是否存在长时间卡住 |
| 指令响应时间 | 记录输入指令时间和机器人状态变化时间 | 计算响应延迟，观察是否出现阻塞 |
| 运行稳定性 | 连续运行站立、步态切换、移动和转向任务 3 轮 | 统计节点崩溃、仿真卡死、机器人摔倒情况 |
| 任务成功率 | 统计 H02-H05 通过次数 | 计算通过次数/总次数 |
| CPU/内存占用 | 采样 ROS、MuJoCo 和控制器进程 | 记录平均值、峰值和异常增长 |

## 7. 结论

当前拓展内容完成了环境检查和测试设计，但受本机环境限制，未完成 kuavo 人形机器人仿真实际运行。后续需要在可用 ROS/MuJoCo 或 Docker 环境中补跑 launch，并将真实运动观察、topic 证据和性能数据补充到测试报告中。

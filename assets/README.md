# MuJoCo 仿真资产

所有尺寸使用米，关节角使用弧度。可将下列 XML 直接传给 `mujoco.MjModel.from_xml_path`。移动文件时需要保留网格、纹理及相对引用。

## 场景与物体

[五指手场景](scenes/inspire_tabletop.xml)和[双指夹爪场景](scenes/dex1_tabletop.xml)分别将固定腿的 G1 与[桌面定义](scenes/tabletop.xml)组合。[桌面预览](scenes/tabletop_view.xml)复用同一份定义，附加地面、灯光和观察相机。修改物体初始位置时编辑对应的独立 XML。

| 物体 | 几何与物理设置 |
| --- | --- |
| [木桌](objects/table.xml) | 固定，宽 90 cm、深 52 cm、高 75 cm |
| [开口盒](objects/bin.xml) | 固定，外尺寸 20 × 20 × 8 cm，内宽 18 cm |
| [红球](objects/ball_red.xml) | 直径 8 cm，45 g |
| [水瓶](objects/bottle.xml) | 高 12 cm、直径 6 cm，瓶身和盖共 16 g，水 125 g。以刚体近似半瓶水的重心与惯量，不模拟液面晃动 |
| [长方体](objects/block.xml) | 5 × 7.5 × 6 cm，55 g |

三个可抓物体均使用自由关节。瓶身网格在 [meshes/](meshes/)，木纹在 [textures/](textures/)。主场景为减小软接触引起的滑移设置了 `impratio=30`。

## Unitree G1

| 末端 | 固定腿入口 | 浮动基座入口 | 固定版执行器 |
| --- | --- | --- | --- |
| Inspire 五指手 | [scene.xml](robots/g1/inspire/scene.xml) | [g1_29_inspire.xml](robots/g1/inspire/g1_29_inspire.xml) | 17 路腰臂 + 24 路手指 |
| Dex1-1 双指夹爪 | [g1_fixed.xml](robots/g1/dex1/g1_fixed.xml) | [g1_29_dex1.xml](robots/g1/dex1/g1_29_dex1.xml) | 17 路腰臂 + 2 路同步开合 |
| Dex3-1 三指手 | [g1_fixed.xml](robots/g1/dex3/g1_fixed.xml) | [g1_29_dex3.xml](robots/g1/dex3/g1_29_dex3.xml) | 17 路腰臂 + 14 路手指 |

浮动版保留 29 个身体关节，未提供平衡策略。改版模型的机载相机名为 `head_d435i`、`left_wrist`、`right_wrist`。相机位姿和深度仅用于仿真，未经实机标定。

## 来源和改动

- **Inspire** 来自 Unitree [Isaac Lab USD 数据集](https://huggingface.co/datasets/unitreerobotics/unitree_sim_isaaclab_usds/tree/7df6282bb9524d1bf2f846636e6e9d2f684bbbed/assets/robots/g1-29dof-inspire-base-fix-usd)。USD 网格和关节转换为 MJCF，调整渲染和控制参数，排除两侧掌部与拇指根部的初始凸包重叠。保留原支架，腕部采用按安装面估计位姿的虚拟相机。网格引用改为相对文件路径，便于与场景合并。
- **Dex1-1** 由 [unitree_ros 的 Mode 15 URDF](https://github.com/unitreerobotics/unitree_ros/blob/42af0795621533717003885bdcbe1c88266a1ce4/robots/g1_description/g1_29dof_mode_15_with_dex1_1.urdf) 和 [相机组件](https://github.com/unitreerobotics/unitree_ros/tree/42af0795621533717003885bdcbe1c88266a1ce4/robots/dexterous_hand_description/dex1_1) 转换。按原网格连通部分区分法兰、外壳和镜头材质。[预览场景](robots/g1/dex1/scene.xml)提供夹爪和法兰特写。
- **Dex3-1** 来自 [xr_teleoperate](https://github.com/unitreerobotics/xr_teleoperate/tree/7e5026e4732cf166bcd1210d7958a75575d5fc95/assets/g1)。保留[原始 MJCF](robots/g1/dex3/g1_body29_hand14.xml)和网格。改版调整了材质、相机、执行器及接触参数，腕部支架与相机外壳为仿真近似件。
- 相机参数参考 [unitree_sim_isaaclab 标定文件](https://github.com/unitreerobotics/unitree_sim_isaaclab/tree/b09314565e771999d6c2741611a3aaf28e70e14f/calib)。固定版使用仿真位置控制和重力补偿。

保留的上游声明包括 [unitree_ros](../licenses/unitree_ros.txt)、[unitree_sim_isaaclab](../licenses/unitree_sim_isaaclab.txt)、[xr_teleoperate](../licenses/xr_teleoperate.txt) 及 [Apache 2.0 全文](../licenses/Apache-2.0.txt)。

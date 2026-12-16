# GraspDock · 抓取实验台

[在线抓取实验台](https://jinjjm.github.io/graspdock/) · [五指灵巧手](https://jinjjm.github.io/graspdock/console/) · [双指夹爪](https://jinjjm.github.io/graspdock/gripper/)

GraspDock 是一个基于 MuJoCo 的 Unitree G1 抓取实验台。你可以直接在浏览器中操控机器人，也可以让 Skydive 通过同一套网页控件操作。

机器人双腿固定，支持 Inspire 五指灵巧手和 Dex1-1 双指夹爪。两个场景共用一张桌子，桌上放有红球、半瓶水、长方体和开口盒。控制台同时显示全景、头部相机和左右腕部相机画面。

## 在线操作

打开上方任一控制台，等待「在线仿真已就绪」。浏览器需要支持 WebGL 2 和 WebAssembly，无需安装 Python 或启动本地服务。首次打开会下载仿真环境和所选模型。每个标签页独立运行，刷新会重置场景。

## 使用 Skydive 抓取

**建议先试 [Dex1-1 双指夹爪](https://jinjjm.github.io/graspdock/gripper/)。** 实测中，Skydive 已成功操控双指夹爪抓起物体。使用 [Inspire 五指灵巧手](https://jinjjm.github.io/graspdock/console/) 时，抓取更难成功，需要配合调整手腕姿态、拇指对掌和手指弯曲程度。

在 Skydive 可操作的浏览器里打开控制台，保持默认的「手动遥操作」模式。Skydive 可以通过鼠标选择机械臂、移动末端、调整腕部姿态和控制夹爪或手指。点击机载画面可测距，接触力和滑速可用于判断物体是否夹稳。

下面是一条可用于双指夹爪的示例指令。

> 打开双指夹爪控制台，保持「手动遥操作」。用左爪抓住桌上的红球，缓慢提起，确认球没有滑落后停住。只使用页面上的画面和控件。

Skydive 作为外部智能体操作网页。项目本身不包含 Skydive 模型或服务，也不会连接真实机器人。

## 预设抓取演示

切换到「仿真调试」并重置场景。五指手可点击「抓红球入盒」，双指夹爪可选择单个物体或点击「依次抓取」，将红球、水瓶和长方体依次放入盒中。演示使用预先求解的关节轨迹，适合检查仿真环境，结果不计入 Skydive 的抓取表现。

![GraspDock 双指夹爪抓取红球](docs/gripper.png)

![GraspDock 五指灵巧手控制台](docs/console.png)

## 在本机启动 Python 服务

需要 Python 3.11 及以上版本和支持 OpenGL 的图形环境。在仓库根目录使用 [uv](https://docs.astral.sh/uv/getting-started/installation/) 启动。

```sh
uv run --locked graspdock
```

第一次启动会创建虚拟环境并安装依赖。浏览器自动打开[项目首页](http://127.0.0.1:8768/)。选择 [01 灵巧手控制台](http://127.0.0.1:8768/console) 或 [02 夹爪控制台](http://127.0.0.1:8768/gripper)。macOS 也可双击 [启动控制台.command](启动控制台.command)。终端按 `Ctrl+C` 关闭服务。

已有 Python 虚拟环境时，也可使用 pip。

```sh
python -m pip install -e .
python -m graspdock
```

端口被占用时可运行 `uv run --locked graspdock --port 8770 --no-browser`，手动打开终端打印的地址。每个标签页有独立的仿真实例，刷新会重新初始化。

## 鼠标操作

先选左侧或右侧末端，再选「平移」或「旋转」。平移可选 1、5、10、25 毫米，旋转可选 1、5、10 度。两种模式分别记住步长，方向按钮每次执行一步。读数区随模式显示掌心或夹爪中心位置、手腕目标角。

- 在整体视角拖动旋转、滚轮缩放。点击机载画面测距，双击回到中心。距离取射线命中的第一个可见表面，可能是手指。
- 五指手可调节四指弯曲、指尖内扣、拇指对掌和拇指弯曲，也可展开 12 个关节单独调节。
- 夹爪可用滑块调节 6–95 mm 的标称开口，或按 1、5、10 mm 步长加减。夹爪中心取腕部偏航连杆局部 X 轴前方 160 mm 处。实测开口由两个滑动关节的位置估算，受力时可能与目标值不同。
- 对准物体后点击「闭合至接触」。出现对向接触后再开启「保持夹持」，小幅试提并检查滑动。接触力来自仿真，不能直接用于实机。
- 切换到「仿真调试」并重置场景。五指手可运行「抓红球入盒」。夹爪可选单件或点击「依次抓取」，左爪抓红球和水瓶，右爪抓长方体，已落稳在盒内的物体会跳过。

调试动作使用固定起始位置和预先求解的关节轨迹，抓放依靠接触和摩擦。移动物体或修改场景后需重新求解轨迹。调试模式还显示末端到最近物体参考点的距离。

点击「仿真急停」会冻结仿真并取消运动目标，点击「恢复仿真」继续。隐藏页面会锁定控制。本机服务还会在心跳超时后锁定控制。人类操作者仍可选用原有键盘快捷键。

[设计分析 · 用鼠标控制灵巧手，从 Sharpa S0 看接触反馈](docs/dexterous-hand-control.md)

## 目录

| 路径 | 内容 |
| --- | --- |
| [graspdock/](graspdock/) | 本地服务、逆运动学、接触反馈与手指控制 |
| [web/](web/) | 在线版和本机版共用的控制台界面 |
| [browser/](browser/) | 浏览器运行环境、MuJoCo 接口和 WebGL 渲染 |
| [assets/](assets/README.md) | 三种 G1 末端模型、一套桌面、独立物体与上游来源 |
| [tests/](tests/) | 资产加载、控制隔离、急停和抓放回归测试 |
| [licenses/](licenses/) | 随模型保留的第三方许可与声明 |

两个控制台分别加载 [Inspire 桌面场景](assets/scenes/inspire_tabletop.xml) 和 [Dex1-1 桌面场景](assets/scenes/dex1_tabletop.xml)，共用一套桌面与物体。Dex3-1 以独立机器人资产提供。

## 在线版构建

在线版和本机版共用网页、Python 控制器、抓取轨迹和 MJCF 模型。在线版的 Web Worker 使用 Pyodide 运行 Python，通过 [bridge.py](browser/bridge.py) 调用 MuJoCo WebAssembly。Three.js 根据物理引擎返回的位姿绘制四路视角。运行时仅从本站加载资源，无需 WebSocket。在线版和本机版的光照与材质略有差异。

在安装 Node.js、Python 3 和 curl 的环境中运行以下命令，访问 [本地静态站点](http://127.0.0.1:8877/) 即可测试在线版。

```sh
npm ci --ignore-scripts
python3 scripts/build_pages.py
python3 -m http.server 8877 --bind 127.0.0.1 --directory build/pages
```

在装有 Chrome 的电脑上，启动静态站点后可在另一个终端运行 `node tests/online.mjs`。测试会禁止访问站外资源，验证四路画面、手动控制、急停和两种预设抓放流程。

## 测试

```sh
uv run --locked python -m unittest discover -s tests -v
```

这些测试无需启动浏览器。提交和拉取请求会触发 [GitHub Actions](.github/workflows/test.yml)。

## 许可

第三方资产按[各自来源和许可](assets/README.md)使用。项目自有代码与资产暂未指定开源许可证。

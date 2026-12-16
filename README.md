# GraspDock · 抓取实验台

[在线抓取实验台](https://jinjjm.github.io/graspdock/) · [五指灵巧手](https://jinjjm.github.io/graspdock/console/) · [双指夹爪](https://jinjjm.github.io/graspdock/gripper/)

使用支持 WebGL 2 和 WebAssembly 的浏览器即可控制，无需安装软件。首次打开会下载运行环境和所选模型。看到「在线仿真已就绪」就可以操作，切换到「仿真调试」可运行预设抓取。每个标签页独立仿真，刷新会重置场景。

通过浏览器操作 MuJoCo 中的 Unitree G1。机器人固定双腿，可选择 Inspire 五指灵巧手或 Dex1-1 双指夹爪，桌上摆有红球、半瓶水、长方体和开口盒。操作者可以拖动全景视角，从头部和双腕观察操作结果，并查看各指接触力。

这个项目提供面向人类和计算机操作智能体的控制界面。默认的 **手动遥操作** 模式仅提供界面控制，不包含 Skydive 模型或服务，也不会连接真实机器人。

## 待验证的实验目标

仅凭四路画面、点选测距和手部接触反馈，Skydive 能否通过鼠标操作控制台，自主操控 G1 将红球、水瓶和长方体逐一抓起并放入盒中？

调试模式下，五指手已验证红球入盒，双指夹爪已验证三件物体依次入盒。Skydive 自主抓放尚未实测。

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

选择左侧或右侧末端，选择「平移」或「旋转」。平移可选 1、5、10、25 毫米，旋转可选 1、5、10 度。两种模式分别记住步长，方向按钮每次执行一步。读数区随模式显示掌心或夹爪中心位置、手腕目标角。


- 在整体视角拖动旋转、滚轮缩放。点击机载画面测距，双击回到中心。距离取射线命中的第一个可见表面，可能是手指。
- 五指手可调节四指弯曲、指尖内扣、拇指对掌和拇指弯曲，也可展开 12 个关节单独调节。
- 夹爪可用滑块调节 6–95 mm 的标称开口，或按 1、5、10 mm 步长加减。夹爪中心取腕部偏航连杆局部 X 轴前方 160 mm 处。实测开口由两个滑动关节的位置估算，受力时可能与目标值不同。
- 对准物体后点击「闭合至接触」。出现对向接触后再开启「保持夹持」，小幅试提并检查滑动。接触力来自仿真，不能直接用于实机。
- 切换到「仿真调试」并重置场景。五指手可运行「抓红球入盒」。夹爪可选单件或点击「依次抓取」，左爪抓红球和水瓶，右爪抓长方体，已落稳在盒内的物体会跳过。

调试动作使用固定起始位置和预先求解的关节轨迹，抓放依靠接触和摩擦。移动物体或修改场景后需重新求解轨迹。调试模式还显示末端到最近物体参考点的距离。

点击「仿真急停」会冻结仿真并取消运动目标，点击「恢复仿真」继续。页面隐藏或心跳超时会锁定控制。人类操作者仍可选用原有键盘快捷键。

[设计分析 · 用鼠标控制灵巧手，从 Sharpa S0 看接触反馈](docs/dexterous-hand-control.md)

## 目录

| 路径 | 内容 |
| --- | --- |
| [graspdock/](graspdock/) | 本地服务、逆运动学、接触反馈与手指控制 |
| [web/](web/) | 控制台 HTML、CSS 和 JavaScript，无需前端构建 |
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

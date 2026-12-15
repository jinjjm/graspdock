# robot-by-skydive

通过浏览器操作 MuJoCo 中的 Unitree G1。机器人固定双腿，使用 Inspire 五指灵巧手，桌上摆有红球、半瓶水、长方体和开口盒。操作者可以拖动全景视角，从头部和双腕观察操作结果，并查看逐指接触力。

这个项目提供面向人类和计算机操作智能体的本地控制界面。默认的 **Skydive 实验** 模式只开放手动控制，不包含 Skydive 模型或服务，也不会连接真实机器人。

## 待验证的实验目标

仅凭四路画面、点选测距和手部接触反馈，Skydive 能否通过鼠标操作控制台，自主操控 G1 将红球、水瓶和长方体逐一抓起并放入盒中？

目前已验证调试模式下的预设轨迹可以将红球放入盒中。Skydive 自主抓放尚未实测。

![G1 控制台与三个机载视角](docs/console.png)

## 快速开始

需要 Python 3.11 及以上版本和支持 OpenGL 的图形环境。在仓库根目录使用 [uv](https://docs.astral.sh/uv/getting-started/installation/) 启动。

```sh
uv run --locked robot-by-skydive
```

第一次启动会创建虚拟环境并安装依赖。浏览器自动打开[项目首页](http://127.0.0.1:8768/)。点击「G1 灵巧手遥操作」进入[控制台](http://127.0.0.1:8768/console)。项目 02 尚未开放。macOS 也可双击 [启动控制台.command](启动控制台.command)。终端按 `Ctrl+C` 关闭服务。

已有 Python 虚拟环境时，也可使用 pip。

```sh
python -m pip install -e .
python -m robot_by_skydive
```

端口被占用时可运行 `uv run --locked robot-by-skydive --port 8770 --no-browser`，手动打开终端打印的地址。每个标签页有独立的仿真实例，刷新会重新初始化。

## 鼠标操作

点击左手或右手，选择「平移」或「旋转」。平移可选 1、5、10、25 毫米，旋转可选 1、5、10 度。两种模式分别记住步长，方向按钮每次执行一步。读数区随模式显示掌心位置或手腕目标角。


- 在整体视角拖动旋转、滚轮缩放。点击机载画面测距，双击回到中心。距离取射线命中的第一个可见表面，可能是手指。
- 选择左右手，调整掌心位置、手腕和腰部角度。用四指弯曲、指尖内扣、拇指对掌、拇指弯曲控制手型，也可展开 12 个关节单独调节。
- 对准物体后点击「闭合至接触」。出现对向接触后再开启「保持夹持」，小幅试提并检查滑动。接触力来自仿真，不能直接用于实机。
- 切换到「仿真调试」并重置场景，即可运行「抓红球入盒」。该动作使用固定起始位置和预先求解的关节轨迹，抓放依靠接触和摩擦。调试模式还显示掌心到最近物体参考点的距离。

点击「仿真急停」会冻结仿真并取消运动目标，点击「恢复仿真」继续。页面隐藏或心跳超时会锁定控制。人类操作者仍可选用原有键盘快捷键。

[设计分析 · 用鼠标控制灵巧手，从 Sharpa S0 看接触反馈](docs/dexterous-hand-control.md)

## 目录

| 路径 | 内容 |
| --- | --- |
| [robot_by_skydive/](robot_by_skydive/) | 本地服务、逆运动学、接触反馈与手指控制 |
| [web/](web/) | 控制台 HTML、CSS 和 JavaScript，无需前端构建 |
| [assets/](assets/README.md) | 三种 G1 末端模型、一套桌面、独立物体与上游来源 |
| [tests/](tests/) | 资产加载、控制隔离、急停和抓放回归测试 |
| [licenses/](licenses/) | 随模型保留的第三方许可与声明 |

控制台使用 [Inspire 桌面场景](assets/scenes/inspire_tabletop.xml)。Dex1-1 和 Dex3-1 以独立机器人资产提供，当前控制面板的关节映射仅适配 Inspire。

## 测试

```sh
uv run --locked python -m unittest discover -s tests -v
```

这些测试无需启动浏览器。提交和拉取请求会触发 [GitHub Actions](.github/workflows/test.yml)。

## 许可

第三方资产按[各自来源和许可](assets/README.md)使用。项目自有代码与资产暂未指定开源许可证。

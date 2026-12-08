# HunkParcel v3.49.0

[下载本版单文件](https://github.com/Veiluna/hunkparcel/releases/download/v3.49.0/hunkparcel.py) · Python 3.10+ · [在线试用最新版本](https://veiluna.github.io/hunkparcel/WORKBENCH_DEMO.html)

**生成位置交接单。** 从自己的本地补丁生成简体中文离线工作台。仅使用 Python 标准库，无需安装依赖、服务器或网络。

```sh
python hunkparcel.py --demo --workbench review.html
```

[五款工具实用上手指南](https://gist.github.com/Veiluna/1f0e3235d7e26d18eb5b4f601e8943e0)。

直接打开生成的 `review.html`，在条目上点击查看详情；上方控件可缩小范围。内置演示明确使用合成数据。生成、选择、导出和备注都不代表已人工审阅。

## 使用自己的文件

```sh
python hunkparcel.py change.diff --workbench review.html
```

如需核对仓库中的合成外部文件，可运行：

```sh
python hunkparcel.py examples/line-coordinates.diff --workbench external.html
```

每次使用新的输出路径；已有文件不会被覆盖。输入解析与 UTF-8 编码完成后才会排他发布 HTML。路径和字段名仍然可见，请按自己的数据敏感程度保存在本地。

## 本版新增操作

在“锚点 JSON”粘贴一个位置数组，点击“生成位置交接单”。页面先显示核验通过的原坐标，再列出未定位数与原因，可单独打印交接单。

打开上述外部样例页面，在“补丁物理行号”填入 `4`，连续两次点击“定位补丁物理行”，再点“查对侧坐标”。三次均显示第 4 行是出现项 1 的 hunk 1 头部。接着在“新侧行号”填入 `3` 并点“查找新侧行”，即可为物理第 7 行保存备注。

## 累积交互能力

- 补丁工作量工作台
- 路径即时搜索
- 独立出现项的 hunk 明细
- 已知文件类别筛选
- 改动行数排序
- 目录工作量分组
- 较大改动阈值
- 无文本 hunk 和元数据检查
- 交接候选选择
- 候选清单视图
- 已选路径清单下载
- hunk 前后导航
- 原补丁物理行定位
- 扩展名筛选
- 新增／删除行数排序
- 键盘遍历文件
- 会话交接备注
- Markdown 交接清单下载
- 两个文件出现项工作量对照
- 可打印的已选摘要
- 正文行三坐标
- 查找旧侧行
- 查找新侧行
- 定位补丁物理行
- 查对侧坐标
- 查询旧侧区间
- 查询新侧区间
- 查看连续改动块
- 定位改动块的上下文
- 检查末行换行标记
- 下一个改动块
- 列出可定位区间
- 下载位置锚点 JSON
- 导入位置锚点
- 批量导入位置锚点
- 保存位置备注
- 下载位置备注 JSON
- 导入位置备注
- 比较两处坐标
- 生成位置交接单

## 证据边界

工作台复用现有补丁解析器，保留重复路径的独立出现项，仅包含统计与定位，不包含补丁正文。二进制增删量保留未知；元数据条目不会伪造文本 hunk。备注只存在当前页面会话中。路径清单包含出现项序号，便于区分同名路径。

原有命令仍然可用：

```sh
python hunkparcel.py --demo --analyze file-workload
python hunkparcel.py change.diff --hunks
python hunkparcel.py --help
```

详见[本版验证记录](VALIDATION.md)。[可选英文参考](README.en.md)保留历史命令说明；其中旧附件链接明确属于历史版本，不作为本版下载。

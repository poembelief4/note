皮肤病变图像分类实验
====================

这套代码复现论文中的 ResNet-18 实验。模型按 114 种皮肤状况做图像分类，随后以留出测试集计算 Fitzpatrick 分组的敏感性与漏诊率。

在本文件夹打开 PowerShell 后运行

  .\run.ps1 -Stage Prepare   读取标注、核对图像、预处理并生成样本划分
  .\run.ps1 -Stage Train     训练、按验证集选权重、预测留出测试集并分析
  .\run.ps1                  如已准备好数据则直接开始训练

每次训练会新建一个带时间戳的 runs 子文件夹。训练过程可以在终端查看，也会写入 train.log。训练脚本使用固定随机种子 20261130，以约 60%、15%、25% 划分数据，训练 30 轮，并按验证集宏平均 F1 选权重。选定模型后才对留出测试集进行预测。

数据目录
--------

  data/fitzpatrick17k-complete.zip  原始图像压缩包
  data/full_metadata.csv         原始图像索引
  data/clean.csv                  Fitzpatrick17k-C 清理版纳入清单
  data/resnet18-complete.pth     ImageNet 预训练权重
  data/SHA256SUMS.txt             上述文件的校验记录
  data/manifest.csv               每张纳入图像的参考标签、分型、来源和划分
  data/preparation.json          样本与分组计数
  data/images/                    预处理后的图像

图像来自 DermSynth3D 研究团队提供的 Fitzpatrick17k 压缩包。
https://github.com/sfu-mial/DermSynth3D#download-the-fitzpatrick17k-dataset

原始图谱、引用和许可见 Fitzpatrick17k 项目。
https://github.com/mattgroh/fitzpatrick17k#data-usage

清理版纳入清单为 Zenodo v1.1 中的 Fitzpatrick17k-C.csv。
https://doi.org/10.5281/zenodo.12739457

训练结果
--------

  train.log           训练进度
  history.json        每一轮的训练指标和验证指标
  selected.pt         以验证指标选中的模型权重
  model_metrics.json  留出测试集准确率、宏平均 F1 和运行环境
  predictions.csv     留出测试集的逐图像预测
  analysis.json       分组漏诊率、置信区间、回归结果与复核分析

当前环境
--------

environment.local.psd1 指向这台电脑上已经验证过的 Python 3.12、CUDA 版 PyTorch 与 SciPy 环境。脚本需要可用的 NVIDIA CUDA GPU 和 BF16 支持。

如需自行建立独立环境，可在已安装 Python 3.12 的电脑上运行

  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
  .\.venv\Scripts\python.exe -m pip install scipy==1.17.1 numpy==2.5.4 pillow==13.0.0

run.ps1 优先使用同目录的 .venv，也接受 -PythonExe 和 -PackagePath 参数。


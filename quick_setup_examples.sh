#!/bin/bash
# Waveware 快速示例配置脚本

echo "=== Waveware 示例配置设置 ==="

# 备份原有配置
if [ -f "config.json" ]; then
    backup_name="config_backup_$(date +%Y%m%d_%H%M%S).json"
    cp config.json "$backup_name"
    echo "✓ 原有配置已备份到: $backup_name"
else
    echo "ℹ 没有找到原有配置文件"
fi

# 复制示例配置
if [ -f "config_with_examples.json" ]; then
    cp config_with_examples.json config.json
    echo "✓ 示例配置已应用"
    echo ""
    echo "配置内容摘要:"
    echo "----------------------------"
    echo "AI通道: 2个 (槽温、压力)"
    echo "DI通道: 2个 (急停、水位报警)"
    echo "AO通道: 2个 (比例阀、加热功率)"
    echo "DO通道: 3个 (加热器、水泵、报警灯)"
    echo ""
    echo "信号: 10个"
    echo "  - 输入: 槽温、压力、急停状态、水位报警"
    echo "  - 输出: 比例阀、加热功率、加热器、水泵、报警灯、电解电源"
    echo ""
    echo "计算通道: 3个"
    echo "  - 温度补偿: 槽温 * 1.1 + 2.5"
    echo "  - 压力转换: 压力 * 10 (MPa→bar)"
    echo "  - 用户输入转4-20mA"
    echo ""
    echo "逻辑规则: 2条"
    echo "  - 超温停加热 (安全规则)"
    echo "  - 低压开水泵 (普通规则)"
    echo "----------------------------"
else
    echo "✗ 找不到示例配置文件: config_with_examples.json"
    exit 1
fi

# 启动提示
echo ""
echo "启动应用:"
echo "  source wavewareenv/bin/activate"
echo "  python app.py"
echo ""
echo "访问地址:"
echo "  主界面:      http://127.0.0.1:5000/"
echo "  自定义界面:  http://127.0.0.1:5000/custom"
echo ""
echo "恢复原有配置:"
echo "  cp $backup_name config.json"

echo ""
echo "✅ 示例配置设置完成"
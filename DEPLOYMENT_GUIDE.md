# Waveware 部署指南

快速在不同环境下部署和更新系统。

## 快速开始

### 1. 基础环境部署
```bash
# 克隆或复制项目
cd /目标路径
cp -r /源路径/waveware .

# 创建虚拟环境
cd waveware
python3 -m venv wavewareenv
source wavewareenv/bin/activate

# 安装依赖
pip install flask pymodbus
```

### 2. 配置文件准备
```bash
# 复制配置文件模板
cp config_example_with_calculations.json config.json

# 编辑配置文件
vim config.json
# 修改串口路径、波特率等硬件参数
```

### 3. 启动应用
```bash
python app.py
# 访问 http://127.0.0.1:5000/
```

## 功能模块部署

### 自定义单元块界面（v1.1.0）
**新增文件**：
```
templates/custom_blocks.html
routes/custom_routes.py
```

**配置步骤**：
1. 复制上述文件到对应目录
2. 更新 `app.py` 添加路由注册
3. 重启应用
4. 访问 `http://127.0.0.1:5000/custom`

### 计算通道功能（v1.2.0）
**新增文件**：
```
modules/calculator.py
routes/calc_routes.py
services/auto_control_with_calc.py
config_example_with_calculations.json
```

**配置步骤**：
1. 复制新增文件
2. 更新 `app.py`：
   - 导入 `calc_bp`
   - 注册路由 `app.register_blueprint(calc_bp)`
   - 修改启动服务为 `from services.auto_control_with_calc import start_runtime`
3. 重启应用
4. 配置计算通道：
   ```bash
   # 查看示例
   curl http://127.0.0.1:5000/api/calculations/examples
   
   # 创建计算通道
   curl -X POST http://127.0.0.1:5000/api/calculations \
     -H "Content-Type: application/json" \
     -d '{"id":"temp_comp","config":{"name":"温度补偿","formula":"raw_temp*1.1+2.5","inputs":{"raw_temp":{"signal":"温度原始","default":20}},"output_signal":"补偿温度","output_unit":"℃"}}'
   ```

## 配置迁移

### 从旧版本升级
```bash
# 1. 备份原有配置
cp config.json config.json.backup

# 2. 添加新功能文件
# 根据CHANGELOG.md中的版本差异复制文件

# 3. 更新主应用文件
# 根据CHANGELOG.md中的修改更新app.py

# 4. 合并配置
# 将新版本的配置字段添加到原有config.json
# 参考config_example_with_calculations.json
```

### 配置文件结构对比
```json
// v1.0.0 基础配置
{
  "ports": {...},
  "channels": {...},
  "signals": {...},
  "logic": [...],
  "safety": {...}
}

// v1.2.0 增强配置（新增calculations字段）
{
  "ports": {...},
  "channels": {...},
  "signals": {...},
  "logic": [...],
  "safety": {...},
  "calculations": {  // 新增
    "calc1": {
      "name": "...",
      "formula": "...",
      "inputs": {...},
      "output_signal": "..."
    }
  }
}
```

## 数据备份

### 重要数据文件
```
config.json              # 系统配置
~/.local/storage/        # 浏览器localStorage数据（自定义界面配置）
```

### 备份命令
```bash
# 完整备份
tar -czf waveware_backup_$(date +%Y%m%d).tar.gz \
  waveware/ \
  ~/.local/storage/waveware_* 2>/dev/null

# 仅配置备份
cp config.json config_backup_$(date +%Y%m%d).json
```

## 故障排除

### 常见问题
1. **端口占用**：
   ```bash
   # 检查端口占用
   lsof -i :5000
   # 或修改端口
   python app.py --port 5001
   ```

2. **依赖缺失**：
   ```bash
   # 重新安装依赖
   pip install -r requirements.txt  # 如果存在
   pip install flask pymodbus
   ```

3. **串口权限**：
   ```bash
   # Linux/Mac下添加串口访问权限
   sudo usermod -a -G dialout $USER
   sudo chmod 666 /dev/rs485_portA
   ```

4. **自定义界面配置丢失**：
   ```bash
   # 导出localStorage
   # 在浏览器开发者工具中执行：
   # JSON.stringify(localStorage)
   # 保存结果到文件
   ```

## 更新检查清单

### 部署前检查
- [ ] 备份原有配置和数据库
- [ ] 阅读CHANGELOG.md了解变更
- [ ] 确认依赖版本兼容性
- [ ] 测试新功能不影响原有功能

### 部署后验证
- [ ] 原版界面访问正常
- [ ] 自定义界面访问正常
- [ ] 计算通道API可用
- [ ] 数据读写功能正常
- [ ] 故障安全机制有效

## 性能优化建议

### 生产环境部署
```bash
# 使用Gunicorn代替开发服务器
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app

# 添加进程守护
# 使用systemd或supervisor管理进程
```

### 监控配置
```bash
# 添加日志记录
python app.py >> waveware.log 2>&1

# 监控资源使用
top -p $(pgrep -f "python app.py")
```

## 联系方式

遇到问题时：
1. 查看 `CHANGELOG.md` 了解修改历史
2. 检查 `DEPLOYMENT_GUIDE.md` 部署步骤
3. 查看日志文件定位问题
4. 记录问题现象便于排查

---
*保持此文件与系统同步更新*
#!/bin/bash
# Waveware 系统更新脚本
# 用于在不同环境间同步系统修改

set -e

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}=== Waveware 系统更新工具 ===${NC}"

# 检查参数
if [ $# -lt 1 ]; then
    echo "用法: $0 <操作>"
    echo "操作:"
    echo "  backup    - 备份当前系统"
    echo "  deploy    - 部署到新环境"
    echo "  update    - 更新现有系统"
    echo "  check     - 检查系统完整性"
    exit 1
fi

OPERATION=$1
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="backup_${TIMESTAMP}"

backup_system() {
    echo -e "${YELLOW}正在备份系统...${NC}"

    mkdir -p "${BACKUP_DIR}"

    # 备份配置文件
    if [ -f "config.json" ]; then
        cp config.json "${BACKUP_DIR}/config.json"
        echo "✓ 配置文件已备份"
    fi

    if [ -f "graphic_layout.json" ]; then
        cp graphic_layout.json "${BACKUP_DIR}/graphic_layout.json"
        echo "✓ 图形布局已备份"
    fi

    # 备份重要数据
    if [ -f "waveware.db" ]; then
        cp waveware.db "${BACKUP_DIR}/waveware.db"
        echo "✓ 数据库已备份"
    fi

    # 创建文件清单
    find . \( -name "*.py" -o -name "*.html" -o -name "*.md" -o -name "*.json" -o -name "*.sh" -o -name "requirements.txt" \) \
        ! -path "*/__pycache__/*" ! -path "./wavewareenv/*" ! -path "./.git/*" ! -path "./backup_*/*" \
        > "${BACKUP_DIR}/file_list.txt"

    # 创建版本信息
    echo "备份时间: ${TIMESTAMP}" > "${BACKUP_DIR}/version.txt"
    echo "系统版本: 根据CHANGELOG.md确定" >> "${BACKUP_DIR}/version.txt"
    if [ -f "CHANGELOG.md" ]; then
        head -20 "CHANGELOG.md" >> "${BACKUP_DIR}/version.txt"
    fi

    # 打包备份
    tar -czf "${BACKUP_DIR}.tar.gz" "${BACKUP_DIR}"
    rm -rf "${BACKUP_DIR}"

    echo -e "${GREEN}✓ 备份完成: ${BACKUP_DIR}.tar.gz${NC}"
}

check_system() {
    echo -e "${YELLOW}检查系统完整性...${NC}"

    REQUIRED_FILES=(
        "app.py"
        "state.py"
        "config.json"
        "requirements.txt"
        "CHANGELOG.md"
        "DEPLOYMENT_GUIDE.md"
    )

    for file in "${REQUIRED_FILES[@]}"; do
        if [ -f "$file" ]; then
            echo -e "✓ $file"
        else
            echo -e "${RED}✗ 缺失: $file${NC}"
        fi
    done

    REQUIRED_DIRS=(
        "modules"
        "routes"
        "services"
        "templates"
    )

    for dir in "${REQUIRED_DIRS[@]}"; do
        if [ -d "$dir" ]; then
            echo -e "✓ 目录: $dir/"
        else
            echo -e "${RED}✗ 缺失目录: $dir/${NC}"
        fi
    done

    # 检查 JSON 配置文件格式
    echo -e "\n${YELLOW}检查配置文件格式...${NC}"
    if command -v python3 &> /dev/null; then
        for cfg in config.json config_template.json config_with_examples.json config_example_with_calculations.json; do
            if [ -f "$cfg" ]; then
                python3 -c "import json, sys; json.load(open(sys.argv[1], encoding='utf-8'))" "$cfg" 2>/dev/null && \
                    echo -e "✓ JSON 有效: $cfg" || \
                    echo -e "${RED}✗ JSON 格式错误: $cfg${NC}"
            fi
        done
    fi

    # 检查虚拟环境与 Python 依赖
    echo -e "\n${YELLOW}检查Python依赖...${NC}"
    PY_BIN="python3"
    if [ -d "wavewareenv" ]; then
        echo -e "✓ 虚拟环境存在"
        if [ -x "wavewareenv/bin/python" ]; then
            PY_BIN="wavewareenv/bin/python"
        fi
    else
        echo -e "${YELLOW}⚠ 虚拟环境不存在，建议创建${NC}"
    fi

    if command -v "$PY_BIN" &> /dev/null; then
        "$PY_BIN" -c "import flask, pymodbus" 2>/dev/null && \
            echo -e "✓ Flask 和 pymodbus 已安装 ($PY_BIN)" || \
            echo -e "${RED}✗ Python依赖缺失 ($PY_BIN)${NC}"
    else
        echo -e "${RED}✗ Python3未安装${NC}"
    fi

    echo -e "${GREEN}检查完成${NC}"
}

deploy_new() {
    echo -e "${YELLOW}部署到新环境...${NC}"

    if [ $# -lt 2 ]; then
        echo "请指定目标目录: $0 deploy <目标路径>"
        exit 1
    fi

    TARGET_DIR="$2"

    if [ -d "$TARGET_DIR" ]; then
        echo -e "${RED}目标目录已存在: $TARGET_DIR${NC}"
        read -p "是否覆盖? (y/n): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            echo "操作取消"
            exit 0
        fi
    fi

    mkdir -p "$TARGET_DIR"

    echo "复制文件到 $TARGET_DIR ..."

    # 复制核心文件，排除环境与临时文件
    tar -cf - \
        --exclude="./wavewareenv" \
        --exclude="./.git" \
        --exclude="./__pycache__" \
        --exclude="*/__pycache__" \
        --exclude="./backup_*" \
        --exclude="./graphic_layout.json" \
        . | tar -xf - -C "$TARGET_DIR"

    echo -e "${GREEN}✓ 文件复制完成${NC}"

    echo "创建虚拟环境..."
    cd "$TARGET_DIR"
    python3 -m venv wavewareenv 2>/dev/null && \
        echo -e "✓ 虚拟环境创建成功" || \
        echo -e "${RED}✗ 虚拟环境创建失败${NC}"

    echo "安装依赖..."
    source wavewareenv/bin/activate
    if [ -f "requirements.txt" ]; then
        pip install -r requirements.txt && \
            echo -e "✓ 依赖安装成功" || \
            echo -e "${RED}✗ 依赖安装失败${NC}"
    else
        pip install flask pymodbus && \
            echo -e "✓ 依赖安装成功" || \
            echo -e "${RED}✗ 依赖安装失败${NC}"
    fi

    echo -e "${GREEN}部署完成！${NC}"
    echo "启动命令:"
    echo "  cd $TARGET_DIR"
    echo "  source wavewareenv/bin/activate"
    echo "  python app.py"
}

update_existing() {
    echo -e "${YELLOW}更新现有系统...${NC}"

    if [ $# -lt 2 ]; then
        echo "请指定更新来源: $0 update <更新包路径>"
        exit 1
    fi

    UPDATE_SRC="$2"

    if [ ! -f "$UPDATE_SRC" ] && [ ! -d "$UPDATE_SRC" ]; then
        echo -e "${RED}更新源不存在: $UPDATE_SRC${NC}"
        exit 1
    fi

    # 备份当前系统
    backup_system

    TMP_EXTRACT=""
    cleanup_tmp() {
        if [ -n "$TMP_EXTRACT" ] && [ -d "$TMP_EXTRACT" ]; then
            rm -rf "$TMP_EXTRACT"
        fi
    }
    trap cleanup_tmp EXIT

    # 如果是压缩包，解压到临时目录
    if [[ "$UPDATE_SRC" == *.tar.gz ]]; then
        echo "解压更新包..."
        TMP_EXTRACT=$(mktemp -d)
        tar -xzf "$UPDATE_SRC" -C "$TMP_EXTRACT"
        # 若压缩包内只有一个顶层目录则进入该目录
        TOP_ITEMS=$(find "$TMP_EXTRACT" -mindepth 1 -maxdepth 1)
        TOP_COUNT=$(printf "%s\n" "$TOP_ITEMS" | grep -c . || true)
        if [ "$TOP_COUNT" -eq 1 ] && [ -d "$TOP_ITEMS" ]; then
            UPDATE_DIR="$TOP_ITEMS"
        else
            UPDATE_DIR="$TMP_EXTRACT"
        fi
    else
        UPDATE_DIR="$UPDATE_SRC"
    fi

    echo "应用更新..."

    if [ -d "$UPDATE_DIR" ]; then
        # 同步代码、模板、脚本、文档与依赖清单（不覆盖 config.json 和 graphic_layout.json）
        find "$UPDATE_DIR" -type f \( -name "*.py" -o -name "*.html" -o -name "*.md" -o -name "*.sh" -o -name "requirements.txt" \) \
            ! -path "*/__pycache__/*" ! -path "*/wavewareenv/*" ! -path "*/.git/*" | \
        while read -r file; do
            rel_path="${file#$UPDATE_DIR/}"
            mkdir -p "$(dirname "$rel_path")"
            if [ ! -f "$rel_path" ]; then
                echo "新增: $rel_path"
            else
                echo "更新: $rel_path"
            fi
            cp "$file" "$rel_path"
            if [[ "$rel_path" == *.sh ]]; then
                chmod +x "$rel_path"
            fi
        done

        if [ -f "$UPDATE_DIR/config_example_with_calculations.json" ]; then
            echo "发现配置示例文件，请按需参考合并到 config.json"
            echo "参考文件: $UPDATE_DIR/config_example_with_calculations.json"
        fi
    fi

    echo -e "${GREEN}更新完成！${NC}"
    echo "请检查以下事项:"
    echo "1. 检查并按需合并配置文件 (config.json)"
    echo "2. 更新依赖 (pip install -r requirements.txt)"
    echo "3. 重启应用"
}

case $OPERATION in
    backup)
        backup_system
        ;;
    deploy)
        deploy_new "$@"
        ;;
    update)
        update_existing "$@"
        ;;
    check)
        check_system
        ;;
    *)
        echo -e "${RED}未知操作: $OPERATION${NC}"
        echo "可用操作: backup, deploy, update, check"
        exit 1
        ;;
esac

echo -e "\n${GREEN}操作完成！${NC}"
echo "详细修改记录请查看: CHANGELOG.md"
echo "部署指南请查看: DEPLOYMENT_GUIDE.md"

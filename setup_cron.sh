#!/bin/bash
# ============================================================
# 设置每日智能简报的定时任务
# 用法: bash setup_cron.sh
# 修改时间: 改下面的 CRON_SCHEDULE 变量即可
# ============================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_FILE="$SCRIPT_DIR/daily-digest.log"

# ⏰ 定时：每天早上 8:00 执行（改这里就行）
CRON_SCHEDULE="0 8 * * *"

# 构建完整的 cron 命令（解决 cron 环境下 PATH 不全的问题）
CRON_CMD="export PATH=/usr/local/bin:/usr/bin:/bin:/opt/homebrew/bin:\$HOME/Library/Python/3.9/bin:\$PATH && cd $SCRIPT_DIR && /usr/bin/python3 main.py >> $LOG_FILE 2>&1"

echo "📋 每日智能简报 - 定时任务设置"
echo "================================"
echo "  执行时间: 每天 08:00"
echo "  脚本路径: $SCRIPT_DIR/main.py"
echo "  日志文件: $LOG_FILE"
echo ""

# 检查是否已存在
EXISTING=$(crontab -l 2>/dev/null | grep "daily-digest/main.py" || true)
if [ -n "$EXISTING" ]; then
    echo "⚠️  已存在定时任务:"
    echo "   $EXISTING"
    echo ""
    read -p "是否替换？(y/n) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "取消操作"
        exit 0
    fi
    # 删除旧的
    crontab -l 2>/dev/null | grep -v "daily-digest/main.py" | crontab -
fi

# 添加新的 cron 任务
(crontab -l 2>/dev/null; echo "$CRON_SCHEDULE $CRON_CMD") | crontab -

echo ""
echo "✅ 定时任务已设置！"
echo ""
echo "常用命令："
echo "  查看定时任务:   crontab -l"
echo "  手动执行一次:   cd $SCRIPT_DIR && python3 main.py"
echo "  查看运行日志:   tail -100 $LOG_FILE"
echo "  删除定时任务:   crontab -l | grep -v 'daily-digest' | crontab -"
echo ""
echo "⚠️  macOS 提示：首次执行 cron 时系统可能弹窗要求授权"
echo "   请在 系统设置 → 隐私与安全性 → 完全磁盘访问权限 中允许 cron"

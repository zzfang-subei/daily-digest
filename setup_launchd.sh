#!/bin/bash
# ============================================================
# 设置每日智能简报 - launchd 定时任务（替代 cron）
# 优势：电脑休眠/关机后唤醒时会自动补执行错过的任务
# 用法: bash setup_launchd.sh
# ============================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PLIST_NAME="com.shanbo.daily-digest"
PLIST_SRC="$SCRIPT_DIR/$PLIST_NAME.plist"
PLIST_DST="$HOME/Library/LaunchAgents/$PLIST_NAME.plist"

echo "📋 每日智能简报 - launchd 定时任务设置"
echo "========================================"
echo "  执行时间: 每天 08:00（休眠唤醒后会补执行）"
echo "  脚本路径: $SCRIPT_DIR/main.py"
echo "  日志文件: $SCRIPT_DIR/daily-digest.log"
echo ""

# 卸载旧的（如果存在）
if launchctl list 2>/dev/null | grep -q "$PLIST_NAME"; then
    echo "⚠️  发现已有任务，先卸载..."
    launchctl unload "$PLIST_DST" 2>/dev/null
fi

# 移除旧的 cron 任务（如果存在）
CRON_EXISTING=$(crontab -l 2>/dev/null | grep "daily-digest/main.py" || true)
if [ -n "$CRON_EXISTING" ]; then
    echo "🔄 移除旧的 cron 任务..."
    crontab -l 2>/dev/null | grep -v "daily-digest/main.py" | crontab -
    echo "   已移除"
fi

# 确保目标目录存在
mkdir -p "$HOME/Library/LaunchAgents"

# 复制 plist 到 LaunchAgents
cp "$PLIST_SRC" "$PLIST_DST"

# 加载
launchctl load "$PLIST_DST"

echo ""
echo "✅ launchd 定时任务已设置！"
echo ""
echo "常用命令："
echo "  查看状态:       launchctl list | grep daily-digest"
echo "  手动触发:       launchctl start $PLIST_NAME"
echo "  手动执行:       cd $SCRIPT_DIR && python3 main.py"
echo "  查看日志:       tail -100 $SCRIPT_DIR/daily-digest.log"
echo "  停用:           launchctl unload $PLIST_DST"
echo "  彻底删除:       launchctl unload $PLIST_DST && rm $PLIST_DST"
echo ""

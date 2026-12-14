package io.github.saycm.huyaplus;

/** Keeps a device-wide startup problem distinct from one game's loading failure. */
enum GameStartResult {
    READY(false, "真实游戏 Activity 已恢复"),
    BUSY(true, "后台游戏会话正在使用或释放中；保留现有会话，空闲后可重新进入触发"),
    HOST_UNAVAILABLE(true, "主屏宿主不可用；返回虎牙主屏页面后可重新进入触发"),
    ROUTE_INVALID(false, "内置游戏路由未匹配，未打开页面"),
    ROOT_UNAVAILABLE(true, "模块 Root 授权不可用，未创建可信后台显示"),
    SERVICE_UNAVAILABLE(true, "模块后台服务不可用；请允许模块自启动和后台运行后重试"),
    CANCELLED(true, "账号、日期或开关已变化，未继续启动"),
    SECONDARY_UNSUPPORTED(true, "系统未声明支持副显示 Activity，本轮不再尝试其他游戏"),
    FRAMES_UNAVAILABLE(true, "后台图像缓冲或处理线程创建失败，本轮不再尝试其他游戏"),
    DISPLAY_UNAVAILABLE(true, "私有虚拟显示创建失败，本轮不再尝试其他游戏"),
    LAUNCH_DENIED(true, "系统拒绝在私有副显示启动游戏，本轮不再尝试其他游戏"),
    LIFECYCLE_UNAVAILABLE(true, "游戏生命周期监听注册失败，本轮不再尝试其他游戏"),
    START_FAILED(false, "游戏 Activity 启动调用异常，释放后检查下一款"),
    START_TIMEOUT(false, "游戏 Activity 在 15 秒内未恢复，释放后检查下一款"),
    ACTIVITY_CLOSED(false, "游戏 Activity 在恢复前已退出，释放后检查下一款"),
    SESSION_STOPPED(true, "后台游戏会话已停止，未确认启动完成");

    final boolean stopQueue;
    final String detail;

    GameStartResult(boolean stopQueue, String detail) {
        this.stopQueue = stopQueue;
        this.detail = detail;
    }
}

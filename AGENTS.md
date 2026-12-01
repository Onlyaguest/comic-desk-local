始终用简体中文。先读 README.md 与 docs/DATA-CONTRACT.md。
不修改 data/ 中已有账本历史。生成的页面快照不提交 Git。默认样例不得扫描用户 HOME、读取全局规则/群聊或调用外部 CLI。
融合源码在 lib/desk/fusion/ 和 app/fusion/；保持现有配色与交互，样例仅放 samples/。真实快照、协作角色、回执及图片缓存均在被忽略的 data/fusion/。
修改代码后运行 bash verify.sh；发布前运行 python3 tools/smoke_release.py 与 python3 tools/audit_release.py --history。审计与空 HOME 自检都包含未暂存候选源码，禁止仅验证旧 HEAD。
当前仓库已公开可见；禁止自动修改可见性、改写远端历史或添加本机主页/自启配置。commit / push 仍须用户确认，先交改动清单、隐私扫描和测试结果。
在线样例版 demo/ 是 tools/build_online_demo.py 的生成物，不手改；改了 app/ 或 samples/ 后重新生成再一起提交，见 docs/ONLINE-DEMO.md。
桌签候选在 app/journal-preview.html，默认首页不启用；书脊、台历与往日布局须单独设计验收。portable.py 只读项目内显式登记数据，不把作者私有技能、空间组网、Roam 或自启配置移入。新增接口继续验证同源、日期、登记文件边界与空 HOME。

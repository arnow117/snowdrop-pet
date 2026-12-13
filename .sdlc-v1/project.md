# 项目上下文：松鼠小屋

## 项目概览与事实边界

本仓库保存一只方屏桌宠的离线原型、制作资产和历史试验。当前主线是固定机位的抱球与取球交互，使用者通过鼠标或触摸移动球，也可点击角色。实时表现由本地程序控制。长期记忆、其他生活场景和独立硬件仍未作为当前主线能力交付。

以下信息依据仓库内的 [README](../README.md)、[package.json](../package.json)、[使用说明](../embrace/reclaim/使用说明.md)、主线源码和资产目录整理。历史试片与自动化模拟是探索证据，不能替代当前版本的正式验收。

## 仓库结构与入口

| 区域 | 路径 | 职责 |
| --- | --- | --- |
| 有声试玩 | `embrace/reclaim/sound/index.html` | 自包含的离线入口，首次交互后启用声音 |
| 无声试玩 | `embrace/reclaim/embrace/client/index.html` | 固定方屏 WebGL 场景 |
| 实时交互 | `embrace/reclaim/embrace/client/app/` | 球的指针输入、角色动作、局部接触与渲染 |
| 音效 | `embrace/reclaim/sound/src/`、`embrace/reclaim/sound/assets/` | 触发、音频打包与已存音色 |
| 三维资产 | `embrace/blend/`、`plates/`、`embrace/reclaim/embrace/web/assets/` | Blender 工程、底图、已导出网格和材质 |
| 自动化测试 | `embrace/reclaim/tests/` | Node 测试覆盖接触计算和取球反应边界 |
| 历史版本 | `archive/`、`prototype/`、`prototype-a2/`、`embrace/round/`、`embrace/cheeks/` | 较早的场景、实现与对照，不能当作当前主线 |
| 文档与依据 | `README.md`、`embrace/reclaim/使用说明.md`、`planner/`、`evidence/` | 使用说明、设计探索与保留的证据 |

## 技术栈与运行配置

| 领域 | 已验证的配置与用途 |
| --- | --- |
| 运行时 | JavaScript 与 Node.js，当前采集环境为 Node.js 25.9.0 |
| 渲染与打包 | Three.js 0.180.0、esbuild 0.25.10，版本由 `package.json` 与锁文件固定 |
| 浏览器和音频 | README 指向支持 WebGL 2 的 Chrome，音频源码使用 Web Audio API。浏览器具体版本未记录 |
| 资产制作 | Blender 4.5 系列工程与 Python 脚本，具体重建说明见 `embrace/README.md` |
| 存储与外部系统 | 当前试玩素材随 HTML 内嵌，README 描述为离线运行。数据库、服务端和正式部署配置均未发现 |

现有依赖及其用途可由配置和源码确认，技术选型的完整历史原因未作为长期规范确认。当前对照参数 `?take=grip` 与 `?take=weight` 见 `embrace/reclaim/使用说明.md`。主线无需登录或外部服务凭据，正式测试框架需要的模型和凭据配置尚未准备。

## 常用命令

以下两项已有运行记录。其余键保留 `none`，不把历史探索脚本当作正式验证命令。

```yaml
commands:
  unit: "npm test"
  coverage: "none"
  e2e: "none"
  typecheck: "none"
  lint: "none"
  build: "npm run build"
```

根 `package.json` 的构建脚本先打包无声页面，再打包声音页面。构建会更新生成 HTML，按 `README.md` 和 `embrace/README.md` 核对资产来源与输出。覆盖率、类型检查和 lint 入口均未确认。

## 验证资源与准备

| 项目 | 已验证的准备或缺口 |
| --- | --- |
| 单元测试 | `embrace/reclaim/tests/contact.test.cjs`、`reclaim.test.cjs`，由根 `npm test` 调用 |
| 浏览器辅助 | `package.json` 声明 playwright-core 1.65.1。历史录制脚本和截图位于 `evidence/`，属于原型探索 |
| 正式 Web E2E | NOT_RUN。尚未发现 tester-army/e2e CLI、Web engine 配置和已提交旅程资产。已有 Playwright 录像不能替代该方式 |
| E2E 环境 | 已有本地离线 HTML 入口。浏览器版本、目标设备、正式测试身份、模型 provider 和凭据来源尚未为正式 E2E 确定 |
| 产物 | `evidence/` 包含选留的截图、录像和诊断，`.gitignore` 忽略该目录的原始产物。仓库中保留的代表证据需按实际版本检查 |
| 安全扫描 | NOT_RUN。未发现项目专用扫描工具、版本、规则配置或报告入口。涉及文件输入、供应链或信任边界变更时需按实际范围准备 |
| CI | 未发现仓库内 workflow 或 CI 产物配置 |

## 变更面映射

```yaml
surfaces:
  - name: "护球版客户端与交互"
    globs: ["embrace/reclaim/embrace/client/**", "embrace/reclaim/tests/**"]
    roles: [client-dev, design, qa]
    modes: [correctness, "e2e:Web"]
  - name: "三维模型、底图与导出资产"
    globs: ["embrace/blend/**", "embrace/generated/**", "embrace/web/**", "embrace/reclaim/embrace/web/assets/**", "plates/**"]
    roles: [client-dev, design, qa]
    modes: [correctness, "e2e:Web"]
  - name: "音效与有声封装"
    globs: ["embrace/reclaim/sound/**", "sound/**"]
    roles: [client-dev, design, qa]
    modes: [correctness, "e2e:Web"]
  - name: "依赖与仓库配置"
    globs: ["package.json", "package-lock.json", ".gitignore", "LICENSE.three.txt"]
    roles: [client-dev, qa, security]
    modes: [correctness, security-scan]
  - name: "历史版本与归档"
    globs: ["archive/**", "prototype/**", "prototype-a2/**", "embrace/client/**", "embrace/round/**", "embrace/cheeks/**"]
    roles: [client-dev, design, qa]
    modes: [correctness, "e2e:Web"]
  - name: "项目说明、设计材料与证据"
    globs: ["AGENTS.md", "README.md", "docs/**", "embrace/*.md", "embrace/reclaim/*.md", "embrace/reclaim/*.mp4", "planner/**", "evidence/**"]
    roles: [domain-expert, design, qa]
    modes: [correctness]
```

映射用于发现候选视角与验证方式。实际变更按受影响的用户旅程、边界及风险确定验证范围，跨多个变更面时补充架构视角。

## 工程约定与限制

仓库根目录的 `package.json` 和 `package-lock.json` 是当前依赖与构建入口。主线前端由 `main.js` 组装场景、角色与指针交互。球、手部网格和音效分别有独立实现。现有 `window.__snow.snapshot()` 是原型的诊断接口，测试和录制依赖其可观察字段。

[制作说明](../embrace/README.md) 描述重导出资产先落在 `embrace/web/assets/`，核对后再同步到当前护球版，避免覆盖历史版本。生成文件、原始录像缓存和本机依赖的忽略规则见 [.gitignore](../.gitignore)。仓库入口指引是 [AGENTS.md](../AGENTS.md)，本次扫描未发现更深层同名指引。

## 已知风险与未确认事实

- 角色与房间使用固定机位和投射纹理，其他视角、照明和遮挡下的保真度尚未验证。
- 指腹接触与软组织是近似计算。模拟数据、原速观感和真实触摸设备上的表现需分别验证。
- 实体设备触控延迟、帧率、功耗、声音输出及硬件适配尚未验证。
- 正式 Web E2E、覆盖率、静态检查、类型检查和安全扫描尚无已确认入口或完整证据。
- 可编辑模型、派生网格、嵌入页面和音效封装需要保持来源一致。重建可能覆盖已有生成物。
- 初期设计文档包含探索性方案，不能自动视为已批准的长期架构约束。

## 部署与运行环境

```yaml
target: other
config_paths: ["package.json", "package-lock.json"]
environments:
  dev: "本地 Node.js 构建和支持 WebGL 2 的浏览器"
  staging: "none"
  canary: "none"
  full: "none"
health_check: "none"
```

当前可观察运行形态是本地离线 HTML。尚未发现托管、容器、更新发布、健康检查或回滚配置。

## 仓库上下文来源

```yaml
root_guidance: "AGENTS.md"
scoped_guidance: []
canonical_documents: ["docs/index.md", "docs/architecture.md", "docs/development.md"]
repo_context:
  status: ready
  analyzed_commit: "99d8c904594fcfb38b566387ff03572e14df62bd"
```

仓库内现有 [文档导航](../docs/index.md)、[运行架构](../docs/architecture.md) 与 [开发指南](../docs/development.md) 是上述路径的实际正文。架构说明描述当前实现，探索记录不自动升级为已确认的长期规范。[README](../README.md) 和 [使用说明](../embrace/reclaim/使用说明.md) 是现有使用入口，[制作说明](../embrace/README.md) 记录模型制作。仓库还提供 [maintain-repo](../.claude/skills/maintain-repo/SKILL.md) 维护入口。

上述 `ready` 是本次 onboard 的扫描快照。[manifest](../.repo-context/manifest.yaml) 和 [evidence](../.repo-context/evidence.json) 记录的 analyzedCommit 与 evidenceDigest 一致，记录的提交与扫描时 HEAD 一致。工作区的未提交改动仍须直接核对。后续提交使 HEAD 改变后，应重新核对两份索引、被分析版本与当前 HEAD 的差异，回到相关文档和源码确认现状。索引不可用或过期时也应直接核对文档和源码。

## AI 可读性

主线入口、依赖、两项命令和历史目录可由根 README 发现。生成 HTML、模型、素材和历史原型并存，修改前需先确定目标版本。正式测试框架和覆盖策略仍是待确认缺口。

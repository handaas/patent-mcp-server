# 专利数据统计

[该MCP服务提供全面的专利信息查询功能，包括专利搜索、专利统计分析等，帮助用户进行专利情报分析、技术创新和知识产权管理。](https://www.handaas.com/)


## 主要功能

- 🔍 企业关键词模糊搜索
- 📄 专利信息搜索
- 📊 企业专利统计分析
- 🏦 质押专利信息查询
- 💳 专利年费及剩余期限查询
- 🔄 专利权转让记录查询
- ⚠️ 专利驳回复审信息查询
- 🏢 企业工商照面、简介与标签查询
- 👥 企业主要人员（董监高）信息查询
- 🕸️ 企业四级股权与对外投资穿透图谱

## 环境要求

- Python 3.10+
- 依赖包：python-dotenv, requests, mcp

## 本地快速启动

### 1. 克隆项目
```bash
git clone https://github.com/handaas/patent-mcp-server
cd patent-mcp-server
```

### 2. 创建虚拟环境&安装依赖

```bash
python -m venv mcp_env && source mcp_env/bin/activate
pip install -r requirements.txt
```

### 3. 环境配置

复制环境变量模板并配置：

```bash
cp .env.example .env
```

编辑 `.env` 文件，配置以下环境变量：

```env
INTEGRATOR_ID=your_integrator_id
SECRET_ID=your_secret_id
SECRET_KEY=your_secret_key
```

### 4. streamable-http启动服务

```bash
python server/mcp_server.py streamable-http
```

服务将在 `http://localhost:8000` 启动。

#### 支持启动方式 stdio 或 sse 或 streamable-http

### 5. Cursor / Cherry Studio MCP配置

```json
{
  "mcpServers": {
    "handaas-mcp-server": {
      "type": "streamableHttp",
      "url": "http://127.0.0.1:8000/mcp"
    }
  }
}
```

## STDIO版安装部署

### 设置Cursor / Cherry Studio MCP配置

```json
{
  "mcpServers": {
    "patent-mcp-server": {
      "command": "uv",
      "args": ["run", "mcp", "run", "{workdir}/server/mcp_server.py"],
      "env": {
        "PATH": "{workdir}/mcp_env/bin:$PATH",
        "PYTHONPATH": "{workdir}/mcp_env",
        "INTEGRATOR_ID": "your_integrator_id",
        "SECRET_ID": "your_secret_id",
        "SECRET_KEY": "your_secret_key"
      }
    }
  }
}
```

## 使用官方Remote服务

### 1. 直接设置Cursor / Cherry Studio MCP配置

```json
{
  "mcpServers": {
    "patent-mcp-server":{
      "type": "streamableHttp",
      "url": "https://mcp.handaas.com/patent/patent_bigdata?token={token}"  
      }
  }
}
```

### 注意：integrator_id、secret_id、secret_key及token需要登录 https://www.handaas.com/ 进行注册开通平台获取


## 可用工具

本服务共提供 **10 个工具**：

| 序号 | 工具英文名 | 工具中文名 | 核心说明 |
| ---: | --- | --- | --- |
| 1 | `patent_bigdata_fuzzy_search` | 关键词查询企业 | 按企业名称、人名、品牌、产品、岗位等关键词模糊查询相关企业列表 |
| 2 | `patent_bigdata_patent_search` | 专利搜索 | 提供专利信息的搜索服务，通过输入专利名称、申请号、申请人或代理机构等信息进行精准或模糊搜索，并… |
| 3 | `patent_bigdata_patent_stats` | 专利统计 | 按专利类型、法律状态与年度分布统计企业技术研发与知产护城河 |
| 4 | `patent_bigdata_pledge_info` | 企业质押专利信息 | 查询企业质押专利信息（专利名称、申请号、质权人、法律状态、代理机构等） |
| 5 | `patent_bigdata_fee_info` | 专利代缴信息 | 分页查询企业专利代缴年费及剩余期限信息（应缴日期、距离缴费剩余天数、当前法律状态等） |
| 6 | `patent_bigdata_transfer_info` | 专利转让信息 | 分页查询企业专利权转让变更记录（转让日期、受让方列表、当前法律状态等） |
| 7 | `patent_bigdata_rejection_info` | 专利驳回复审信息 | 查询企业专利驳回复审信息（被驳回或处于复审中的专利及当前法律状态） |
| 8 | `patent_bigdata_enterprise_base_info` | 工商照面 | 获取企业工商登记信息、企业简介与业务标签，识别主营业务方向 |
| 9 | `patent_bigdata_enterprise_main_person_info` | 主要人员 | 查询工商公示的法定代表人、董事、监事与高级管理人员任职清单 |
| 10 | `patent_bigdata_four_level_graph` | 企业四级图谱 | 一次性获取向上四级股东与向下四级对外投资结构，辅助关联关系排查 |

### 1. patent_bigdata_fuzzy_search
**功能**: 企业关键词模糊查询

根据提供的企业名称、人名、品牌、产品、岗位等关键词模糊查询相关企业列表。

**参数**:
- `matchKeyword` (必需): 匹配关键词 - 查询各类信息包含匹配关键词的企业
- `pageIndex` (可选): 分页开始位置
- `pageSize` (可选): 分页结束位置 - 一页最多获取50条数据

**返回值**:
- `total`: 总数
- 其他企业相关信息

### 2. patent_bigdata_patent_search
**功能**: 专利信息搜索

通过输入专利名称、申请号、申请人或代理机构等信息进行精准或模糊搜索，并按指定的专利类型进行筛选。

**参数**:
- `matchKeyword` (必需): 匹配关键词 - 专利名称/专利申请号/公布公告号/申请人/代理机构
- `pageSize` (可选): 分页大小 - 一页最多获取50条数据
- `patentType` (可选): 专利类型 - 发明申请，实用新型，发明授权，外观设计
- `keywordType` (可选): 搜索方式 - 专利名称，申请号/公开号，申请人，代理机构，默认全部匹配
- `pageIndex` (可选): 页码 - 从1开始

**返回值**:
- `resultList`: 专利列表
  - `_id`: 专利id
  - `calPatentLegalStatus`: 专利状态
  - `patentAgency`: 代理机构
  - `patentAgencyNameId`: 代理机构id
  - `patentApplicantName`: 申请人名称
  - `patentApplicationDate`: 专利申请日期
  - `patentApplicantNameId`: 申请人id
  - `patentIPC`: IPC分类号
  - `patentName`: 专利名称
  - `patentApplicationNum`: 专利申请号
  - `patentPubNum`: 专利公告号
  - `patentPubDate`: 专利公告日期
  - `patentType`: 专利类型
- `total`: 专利总数

### 3. patent_bigdata_patent_stats
**功能**: 企业专利统计分析

根据提供的企业信息查询企业的专利情况，包括专利状态分布、专利申请与授权趋势、以及按专利类型分布的专利数量等。

**参数**:
- `matchKeyword` (必需): 匹配关键词 - 企业名称/注册号/统一社会信用代码/企业id
- `keywordType` (可选): 主体类型 - name：企业名称，nameId：企业id，regNumber：注册号，socialCreditCode：统一社会信用代码

**返回值**:
- `patentDivAppLegalStat`: 专利状态分布
  - `patentCount`: 专利数量
  - `patentDivAppLegal`: 专利状态名称
- `patentTypeAppTimeStat`: 专利申请趋势
  - `appearanceDesignPatentCount`: 外观设计专利数量
  - `inventionLicPatentCount`: 发明授权专利数量
  - `inventionAppPatentCount`: 发明申请专利数量
  - `year`: 年份
- `patentTypePubTimeStat`: 专利授权趋势
  - `utilityModelPatentCount`: 实用新型专利数量
  - `appearanceDesignPatentCount`: 外观设计专利数量
  - `year`: 年份
- `patentTypeStat`: 专利类型分布

### 4. patent_bigdata_pledge_info
**功能**: 质押专利信息查询

查询企业的专利质押记录，包含专利名称、申请号、质权人、法律状态与代理机构等信息。

**参数**:
- `matchKeyword` (必需): 匹配关键词 - 企业名称/注册号/统一社会信用代码/企业id
- `keywordType` (可选): 主体类型 - name：企业名称，nameId：企业id，regNumber：注册号，socialCreditCode：统一社会信用代码

**返回值**:
- 企业质押专利明细列表

### 5. patent_bigdata_fee_info
**功能**: 专利年费及剩余期限查询

分页查询企业专利代缴年费及剩余期限信息，包含应缴日期、距离缴费剩余天数及当前法律状态。

**参数**:
- `matchKeyword` (必需): 匹配关键词 - 企业名称/注册号/统一社会信用代码/企业id
- `pageIndex` (可选): 页码 - 从1开始，默认1
- `pageSize` (可选): 分页大小 - 一页最多获取50条数据，默认10
- `keywordType` (可选): 主体类型 - name：企业名称，nameId：企业id，regNumber：注册号，socialCreditCode：统一社会信用代码

**返回值**:
- `total`: 总数
- `resultList`: 专利年费及剩余期限明细列表

### 6. patent_bigdata_transfer_info
**功能**: 专利权转让记录查询

分页查询企业专利权转让变更记录，包含转让日期、受让方列表及当前法律状态。

**参数**:
- `matchKeyword` (必需): 匹配关键词 - 企业名称/注册号/统一社会信用代码/企业id
- `pageIndex` (可选): 页码 - 从1开始，默认1
- `pageSize` (可选): 分页大小 - 一页最多获取50条数据，默认10
- `keywordType` (可选): 主体类型 - name：企业名称，nameId：企业id，regNumber：注册号，socialCreditCode：统一社会信用代码

**返回值**:
- `total`: 总数
- `resultList`: 专利权转让记录列表

### 7. patent_bigdata_rejection_info
**功能**: 专利驳回复审信息查询

查询企业被驳回或处于复审中的专利及当前法律状态信息。

**参数**:
- `matchKeyword` (必需): 匹配关键词 - 企业名称/注册号/统一社会信用代码/企业id
- `keywordType` (可选): 主体类型 - name：企业名称，nameId：企业id，regNumber：注册号，socialCreditCode：统一社会信用代码

**返回值**:
- 企业专利驳回及复审记录列表

### 8. patent_bigdata_enterprise_base_info
**功能**: 工商照面

输入企业全称查询工商登记照面信息、企业简介和业务标签，用于核验企业基础注册属性及识别主营业务方向。

**参数**:
- `keyword` (必需): 企业全称

**返回值**:
- `base_info`: 企业工商登记基础信息（统一社会信用代码、法定代表人、注册资本、成立日期、所属行业、经营范围与登记状态等）
- `desc`: 企业简介
- `tag`: 企业业务标签列表

### 9. patent_bigdata_enterprise_main_person_info
**功能**: 主要人员

查询企业工商公示的主要人员信息，返回董事、监事、经理及其他高级管理人员姓名与职务，用于高管交叉任职与关联核查。

**参数**:
- `keyword` (必需): 企业全称

**返回值**:
- 企业主要人员列表（含人员姓名、职务名称与关联主体标识等）

### 10. patent_bigdata_four_level_graph
**功能**: 企业四级图谱

一次性查询企业向上四级股东（工商公示及最新公示）与向下四级对外投资穿透图谱，用于集团股权结构梳理与关联主体核查。

**参数**:
- `matchKeyword` (必需): 企业名称、企业ID、注册号或统一社会信用代码
- `keywordType` (可选): 主体类型枚举（name/nameId/regNumber/socialCreditCode），默认 name

**返回值**:
- `calHolderList`: 工商公示股东多级穿透树
- `calStockHolderList`: 最新公示股东多级穿透树
- `calInvestList`: 对外投资多级穿透树
- `isHolderOverLength` / `isInvestOverLength`: 列表是否超长截断标记

## 使用场景

1. **专利代理机构**: 获取竞争对手的专利布局情况
2. **研发人员**: 查找特定领域的已有专利以规避侵权
3. **企业技术创新**: 进行专利情报分析，判断市场竞争态势
4. **投资分析**: 评估企业创新能力和技术储备
5. **法律诉讼**: 专利侵权风险评估
6. **科技项目评估**: 了解技术领域专利分布

## 使用注意事项

1. **企业全称要求**: 在调用需要企业全称的接口时，如果没有企业全称则先调取patent_bigdata_fuzzy_search接口获取企业全称
2. **分页限制**: 一页最多获取50条数据
3. **专利类型**: 支持按发明申请、实用新型、发明授权、外观设计等类型筛选
4. **搜索方式**: 支持按专利名称、申请号、申请人、代理机构等多种方式搜索
5. **统计分析**: 提供专利状态分布、申请趋势、授权趋势等多维度统计分析

## 使用提问示例

### patent_bigdata_fuzzy_search (企业关键词模糊搜索)
1. 帮我查找包含"华为"关键词的企业信息
2. 搜索与"小米"相关的企业列表
3. 查询名称中包含"大疆"的公司

### patent_bigdata_patent_search (专利信息搜索)
1. 查询华为技术有限公司申请的所有专利
2. 搜索关键词为"5G通信"的专利信息
3. 查找申请号为"CN202012345678"的专利详情

### patent_bigdata_patent_stats (企业专利统计分析)
1. 分析华为近几年的专利申请趋势
2. 查询腾讯科技的专利类型分布统计
3. 阿里巴巴集团的专利授权趋势如何？

### patent_bigdata_pledge_info (质押专利信息查询)
1. 查询某企业是否存在专利质押记录

### patent_bigdata_fee_info (专利年费及剩余期限查询)
1. 查询某企业近期需要缴纳年费的专利明细

### patent_bigdata_transfer_info (专利权转让记录查询)
1. 查询某企业的专利权转让变更记录

### patent_bigdata_rejection_info (专利驳回复审信息查询)
1. 查询某企业被驳回或处于复审中的专利情况

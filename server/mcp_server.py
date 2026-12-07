# 全局导入
import json
import os
from hashlib import md5
from typing import Annotated, Any
import requests
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from pydantic import Field
import sys
import threading
import time
from requests.adapters import HTTPAdapter

load_dotenv()

mcp = FastMCP("专利数据统计", instructions="专利数据统计", dependencies=["python-dotenv", "requests"])

INTEGRATOR_ID = os.environ.get("INTEGRATOR_ID")
SECRET_ID = os.environ.get("SECRET_ID")
SECRET_KEY = os.environ.get("SECRET_KEY")

DEFAULT_PRODUCT_QPS = 5.0


def _resolve_product_qps(default: float = DEFAULT_PRODUCT_QPS) -> float:
    raw = os.environ.get("HANDAAS_PRODUCT_QPS")
    if raw is None or not str(raw).strip():
        return default
    try:
        val = float(str(raw).strip())
    except ValueError:
        return default
    if val != val or val == float("inf") or val == float("-inf"):
        return default
    return val


_RATE_LIMIT_SLEEP = time.sleep


class _ProductRateLimiter:
    """相同 product_id 的单机频率限制器（默认 5 QPS，不同商品互不阻塞）。"""

    def __init__(self, qps=None, sleep_fn=None):
        self._fixed_qps = qps
        self._sleep = sleep_fn or _RATE_LIMIT_SLEEP
        self._lock = threading.Lock()
        self._next_allowed = {}

    def _qps(self) -> float:
        return _resolve_product_qps() if self._fixed_qps is None else self._fixed_qps

    def acquire(self, product_id: str) -> float:
        qps = self._qps()
        if qps <= 0 or not product_id:
            return 0.0
        interval = 1.0 / qps
        with self._lock:
            now = time.monotonic()
            if len(self._next_allowed) > 1024:
                self._next_allowed = {k: v for k, v in self._next_allowed.items() if v > now}
            scheduled = self._next_allowed.get(product_id, now)
            if scheduled < now:
                scheduled = now
            self._next_allowed[product_id] = scheduled + interval
            wait = scheduled - now
        if wait > 0:
            self._sleep(wait)
        return wait

    def reset(self, product_id=None) -> None:
        with self._lock:
            if product_id is None:
                self._next_allowed.clear()
            else:
                self._next_allowed.pop(product_id, None)


_PRODUCT_RATE_LIMITER = _ProductRateLimiter()


_HTTP_SESSION_LOCK = threading.Lock()
_HTTP_SESSION = None


def _get_http_session():
    global _HTTP_SESSION
    if _HTTP_SESSION is None:
        with _HTTP_SESSION_LOCK:
            if _HTTP_SESSION is None:
                sess = requests.Session()
                adapter = HTTPAdapter(pool_connections=16, pool_maxsize=32)
                sess.mount("https://", adapter)
                sess.mount("http://", adapter)
                _HTTP_SESSION = sess
    return _HTTP_SESSION


def _is_unpatched_requests_post() -> bool:
    fn = getattr(requests, "post", None)
    return (
        callable(fn)
        and getattr(fn, "__module__", "") == "requests.api"
        and getattr(fn, "__name__", "") == "post"
    )


def _post_gateway(url, **kwargs):
    if not _is_unpatched_requests_post():
        return requests.post(url, **kwargs)
    return _get_http_session().post(url, **kwargs)


def call_api(product_id: str, params: dict) -> dict:
    """
    调用API接口
    
    参数:
      - product_id: 数据产品ID
      - params: 接口参数
    
    返回:
      - 接口返回的JSON数据
    """
    if not params:
        params = {}
    
    if not INTEGRATOR_ID:
        return {"error": "对接器ID不能为空"}
    
    if not SECRET_ID:
        return {"error": "密钥ID不能为空"}
    
    if not SECRET_KEY:
        return {"error": "密钥不能为空"}
    
    if not product_id:
        return {"error": "产品ID不能为空"}
    
    call_params = {
        "product_id": product_id,
        "secret_id": SECRET_ID,
        "params": json.dumps(params, ensure_ascii=False)
    }
    
    # 生成签名
    keys = sorted(list(call_params.keys()))
    params_str = ""
    for key in keys:
        params_str += str(call_params[key])
    params_str += SECRET_KEY
    sign = md5(params_str.encode("utf-8")).hexdigest()
    call_params["signature"] = sign
    
    # 调用API
    url = f'https://console.handaas.com/api/v1/integrator/call_api/{INTEGRATOR_ID}'
    try:
        _PRODUCT_RATE_LIMITER.acquire(product_id)
        response = _post_gateway(url, data=call_params, timeout=30)
        if response.status_code == 200:
            try:
                response_json = response.json()
            except ValueError:
                return "查询失败：上游返回非 JSON 响应"
            if not isinstance(response_json, dict):
                return "查询失败：上游返回非对象响应"
            return response_json.get("data", None) or response_json.get("msgCN", None) or response_json
        else:
            return f"接口调用失败，状态码：{response.status_code}"
    except requests.Timeout:
        return "查询失败：上游请求超时"
    except Exception:
        return "查询失败"


def _pagination_error(
    page_index: Any,
    page_size: Any,
    maximum: int = 50,
    allow_none_index: bool = False,
) -> dict | None:
    if page_index is None:
        if not allow_none_index:
            return {"error": "pageIndex 必须为大于等于 1 的整数", "parameter": "pageIndex"}
    elif isinstance(page_index, bool) or not isinstance(page_index, int) or page_index < 1:
        return {"error": "pageIndex 必须为大于等于 1 的整数", "parameter": "pageIndex"}
    if isinstance(page_size, bool) or not isinstance(page_size, int) or not 1 <= page_size <= maximum:
        return {"error": f"pageSize 必须为 1 到 {maximum} 之间的整数", "parameter": "pageSize"}
    return None


@mcp.tool()
def patent_bigdata_patent_search(
    matchKeyword: str,
    pageSize: Annotated[int, Field(ge=1, le=50)] = 10,
    patentType: str = None,
    keywordType: str = None,
    pageIndex: Annotated[int | None, Field(ge=1)] = None,
) -> dict:
    """
    该接口的功能是提供专利信息的搜索服务，通过输入专利名称、申请号、申请人或代理机构等信息进行精准或模糊搜索，并按指定的专利类型进行筛选，返回符合条件的专利详细信息列表。这个接口的使用场景包括：专利代理机构通过该接口获取竞争对手的专利布局情况，研发人员查找特定领域的已有专利以规避侵权，或者企业在技术创新过程中进行专利情报分析，以便判断市场竞争态势和寻找合作机会。


    请求参数:
    - matchKeyword: 匹配关键词 类型：string - 专利名称/专利申请号/公布公告号/申请人/代理机构
    - pageSize: 分页大小 类型：int - 一页最多获取50条数据，范围 1-50
    - patentType: 专利类型 类型：select - 专利类型枚举（发明申请，实用新型，发明授权，外观设计）
    - keywordType: 搜索方式 类型：select - 搜索方式枚举（专利名称，申请号/公开号，申请人，代理机构)，默认全部匹配
    - pageIndex: 页码 类型：int - 默认从1开始

    返回参数:
    - resultList: 结果列表 类型：list of dict
        - _id: 专利id 类型：string
        - calPatentLegalStatus: 专利状态 类型：string
        - patentAgency: 代理机构 类型：string
        - patentAgencyNameId: 代理机构id 类型：string
        - patentApplicantName: 申请人名称 类型：string
        - patentApplicationDate: 专利申请日期 类型：string
        - patentApplicantNameId: 申请人id 类型：string
        - patentIPC: IPC分类号 类型：list of str
        - patentName: 专利名称 类型：string
        - patentApplicationNum: 专利申请号 类型：string
        - patentPubNum: 专利公告号 类型：string
        - patentPubDate: 专利公告日期 类型：string
        - patentType: 专利类型 类型：string
    - total: 总数 类型：int
    """
    if error := _pagination_error(pageIndex, pageSize, 50, allow_none_index=True):
        return error

    # 构建请求参数
    params = {
        'matchKeyword': matchKeyword,
        'pageSize': pageSize,
        'patentType': patentType,
        'keywordType': keywordType,
        'pageIndex': pageIndex,
    }

    # 过滤None值
    params = {k: v for k, v in params.items() if v is not None}

    # 调用API
    return call_api('66b338e274bf098447db7f37', params)


@mcp.tool()
def patent_bigdata_patent_stats(matchKeyword: str, keywordType: str = None) -> dict:
    """
    该接口的功能是根据提供的企业信息查询企业的专利情况，包括专利状态分布、专利申请与授权趋势、以及按专利类型分布的专利数量等。此接口可用于企业内部专利管理与分析、行业竞争态势研究、以及投资者评估企业创新能力和技术储备时的数据支持。通常适用于需要了解企业在专利方面详细布局的场景，如市场分析、科技项目评估、以及法律诉讼风险评估等。


    请求参数:
    - matchKeyword: 匹配关键词 类型：string - 企业名称/注册号/统一社会信用代码/企业id，如果没有企业全称则先调取fuzzy_search接口获取企业全称。
    - keywordType: 主体类型 类型：select - 主体类型枚举（name：企业名称，nameId：企业id，regNumber：注册号，socialCreditCode：统一社会信用代码）

    返回参数:
    - patentDivAppLegalStat: 专利状态分布 类型：list of dict
        - patentCount: 专利数量 类型：int
        - patentDivAppLegal: 专利状态名称 类型：string
    - patentTypeAppTimeStat: 专利申请趋势 类型：list of dict
        - appearanceDesignPatentCount: 外观设计专利数量 类型：int
        - inventionLicPatentCount: 发明授权专利数量 类型：int
        - inventionAppPatentCount: 发明申请专利数量 类型：int
        - utilityModelPatentCount: 实用新型专利数量 类型：int
        - year: 年份 类型：string
    - patentTypePubTimeStat: 专利授权趋势 类型：list of dict
        - inventionAppPatentCount: 发明申请专利数量 类型：int
        - inventionLicPatentCount: 发明授权专利数量 类型：int
        - utilityModelPatentCount: 实用新型专利数量 类型：int
        - appearanceDesignPatentCount: 外观设计专利数量 类型：int
        - year: 年份 类型：string
    - patentTypeStat: 专利类型分布 类型：dict
        - inventionAppPatentCount: 发明申请专利数量 类型：int
        - inventionLicPatentCount: 发明授权专利数量 类型：int
        - utilityModelPatentCount: 实用新型专利数量 类型：int
        - appearanceDesignPatentCount: 外观设计专利数量 类型：int
    """
    # 构建请求参数
    params = {
        'matchKeyword': matchKeyword,
        'keywordType': keywordType,
    }

    # 过滤None值
    params = {k: v for k, v in params.items() if v is not None}

    # 调用API
    return call_api('66d5b7df537c3f61d646c230', params)


@mcp.tool()
def patent_bigdata_fuzzy_search(
    matchKeyword: str,
    pageIndex: Annotated[int, Field(ge=1)] = 1,
    pageSize: Annotated[int, Field(ge=1, le=50)] = 50,
) -> dict:
    """
    该接口的功能是根据提供的企业名称、人名、品牌、产品、岗位等关键词模糊查询相关企业列表。返回匹配的企业列表及其详细信息，用于查找和识别特定的企业信息。


    请求参数:
    - matchKeyword: 匹配关键词 类型：string - 查询各类信息包含匹配关键词的企业
    - pageIndex: 分页开始位置 类型：int - 默认从1开始
    - pageSize: 分页结束位置 类型：int - 一页最多获取50条数据，范围 1-50

    返回参数:
    - total: 总数 类型：int
    - resultList:查询返回企业信息列表 类型：list of dict:
        - annualTurnover: 年营业额 类型：string
        - formerNames: 曾用名 类型：list of string
        - address: 注册地址 类型：string
        - foundTime: 成立时间 类型：string
        - enterpriseType: 企业主体类型 类型：string
        - legalRepresentative: 法定代表人 类型：string
        - legalRepresentativeId: 法定代表人id 类型：string
        - homepage: 企业官网 类型：string
        - prmtKeys: 推广关键词 类型：list of string
        - operStatus: 企业状态 类型：string
        - logo: 企业logo 类型：string
        - nameId: 企业id 类型：string
        - regCapitalCoinType: 注册资本币种 类型：string
        - regCapitalValue: 注册资本金额 类型：int
        - name: 企业名称 类型：string
        - catchReason: 命中原因 类型：dict
            - catchReason.name: 企业名称 类型：list of string
            - catchReason.formerNames: 曾用名 类型：list of string
            - catchReason.holderList: 股东 类型：list of string
            - catchReason.recruitingName: 招聘岗位 类型：list of string
            - catchReason.address: 地址 类型：list of string
            - catchReason.operBrandList: 品牌 类型：list of string
            - catchReason.goodsNameList: 产品名称 类型：list of string
            - catchReason.phoneList: 固话 类型：list of string
            - catchReason.emailList: 邮箱 类型：list of string
            - catchReason.mobileList: 手机 类型：list of string
            - catchReason.patentNameList: 专利 类型：list of string
            - catchReason.certNameList: 资质证书 类型：list of string
            - catchReason.prmtKeys: 推广关键词 类型：list of string
            - catchReason.socialCreditCode: 统一社会信用代码 类型：list of string
    """
    if error := _pagination_error(pageIndex, pageSize, 50):
        return error

    # 构建请求参数
    params = {
        'matchKeyword': matchKeyword,
        'pageIndex': pageIndex,
        'pageSize': pageSize,
    }

    # 过滤None值
    params = {k: v for k, v in params.items() if v is not None}

    # 调用API
    return call_api('675cea1f0e009a9ea37edaa1', params)


@mcp.tool()
def patent_bigdata_pledge_info(matchKeyword: str, keywordType: str = None) -> dict:
    """
    查询企业质押专利信息（专利名称、申请号、质权人、法律状态、代理机构等）。
    """
    params = {'matchKeyword': matchKeyword, 'keywordType': keywordType}
    params = {k: v for k, v in params.items() if v is not None}
    return call_api('66d5b7e0537c3f61d646c37d', params)


@mcp.tool()
def patent_bigdata_fee_info(
    matchKeyword: str,
    pageIndex: Annotated[int, Field(ge=1)] = 1,
    pageSize: Annotated[int, Field(ge=1, le=50)] = 10,
    keywordType: str = None,
) -> dict:
    """
    分页查询企业专利代缴年费及剩余期限信息（应缴日期、距离缴费剩余天数、当前法律状态等）。
    """
    if error := _pagination_error(pageIndex, pageSize, 50):
        return error
    params = {
        'matchKeyword': matchKeyword,
        'pageIndex': pageIndex,
        'pageSize': pageSize,
        'keywordType': keywordType,
    }
    params = {k: v for k, v in params.items() if v is not None}
    return call_api('66d5b7df537c3f61d646c21c', params)


@mcp.tool()
def patent_bigdata_transfer_info(
    matchKeyword: str,
    pageIndex: Annotated[int, Field(ge=1)] = 1,
    pageSize: Annotated[int, Field(ge=1, le=50)] = 10,
    keywordType: str = None,
) -> dict:
    """
    分页查询企业专利权转让变更记录（转让日期、受让方列表、当前法律状态等）。
    """
    if error := _pagination_error(pageIndex, pageSize, 50):
        return error
    params = {
        'matchKeyword': matchKeyword,
        'pageIndex': pageIndex,
        'pageSize': pageSize,
        'keywordType': keywordType,
    }
    params = {k: v for k, v in params.items() if v is not None}
    return call_api('66d5b7df537c3f61d646c25b', params)


@mcp.tool()
def patent_bigdata_rejection_info(matchKeyword: str, keywordType: str = None) -> dict:
    """
    查询企业专利驳回复审信息（被驳回或处于复审中的专利及当前法律状态）。
    """
    params = {'matchKeyword': matchKeyword, 'keywordType': keywordType}
    params = {k: v for k, v in params.items() if v is not None}
    return call_api('66d5b7df537c3f61d646c26f', params)




# =============================================================================
# 领域深度分析内化增强工具（原实验期跨源验证高价值工具合并入本服务，实现单 MCP 闭环）
# =============================================================================

@mcp.tool()
def patent_bigdata_enterprise_base_info(keyword: str) -> dict:
    """
    该接口通过输入企业全称查询企业工商信息、企业简介和企业标签，可根据真实返回识别公司是做什么的及其主营方向。如果没有全称则需要先调用关键词模糊查询企业接口进行补全后，再调用该接口。

    参数:
      - keyword: 企业全称 类型：string
    返回值:
      - base_info: 企业工商信息 类型：list of dict:
      - desc: 企业简介 类型：string
      - tag: 企业标签 类型：list of dict:
    """
    try:
        # 调用模糊搜索接口
        enterprise_base_info = call_api("66dbccbec7a7e3460f5e613f", {"matchKeyword": keyword})
        enterprise_desc = call_api("6682b0b370f56cb7d77701e0", {"matchKeyword": keyword})
        enterprise_tag = call_api("669e531ce1fd7bff82321d8d", {"matchKeyword": keyword})

        return {
            "base_info": enterprise_base_info,
            "desc": enterprise_desc,
            "tag": enterprise_tag
        }
    except Exception as e:
        return "查询失败"


@mcp.tool()
def patent_bigdata_enterprise_main_person_info(keyword: str) -> dict:
    """
    该接口通过输入企业全称查询企业的主要人员信息，主要人员信息来源于工商公示。如果没有全称则需要先调用关键词模糊查询企业接口进行补全后，再调用该接口。

    参数:
      - keyword: 企业全称 类型：string

    返回值:
      - resultList: 对外投资结果列表 类型：list of dict:
        - name: 成员名称 类型：string
        - position: 职位 类型：list of dict:
        - ratio: 持股比例 类型：float
        - relatedEnterpriseCurrentNum: 现任职企业数 类型：int
        - relatedEnterpriseHistoryNum: 曾任职企业数 类型：int
      - total: 总数 类型：int
    """
    try:
        # 调用模糊搜索接口
        main_person_info = call_api("669fa60021b2cee211ad3ef2", {"matchKeyword": keyword})
        return main_person_info
    except Exception as e:
        return "查询失败"


@mcp.tool()
def patent_bigdata_four_level_graph(matchKeyword: str, keywordType: str = "name") -> dict:
    """
    一次性查询企业四级股权与对外投资穿透图谱。

    参数:
      - matchKeyword: 企业名称、企业ID、注册号或统一社会信用代码 类型：string
      - keywordType: 主体类型枚举（name/nameId/regNumber/socialCreditCode），默认 name
    返回值:
      - calHolderList: 工商公示股东多级穿透树
      - calStockHolderList: 最新公示股东多级穿透树
      - calInvestList: 对外投资多级穿透树
      - isHolderOverLength: 股东列表是否超长截断
      - isInvestOverLength: 对外投资是否超长截断
    """
    params = {"matchKeyword": matchKeyword, "keywordType": keywordType or "name"}
    return call_api("66b0a51fce5e524754b85009", params)

if __name__ == "__main__":
    print("正在启动MCP服务...")
    # 解析第一个参数
    if len(sys.argv) > 1:
        start_type = sys.argv[1]
    else:
        start_type = "stdio"

    print(f"启动方式: {start_type}")
    if start_type == "stdio":
        print("正在使用stdio方式启动MCP服务器...")
        mcp.run(transport="stdio")
    if start_type == "sse":
        print("正在使用sse方式启动MCP服务器...")
        mcp.run(transport="sse")
    elif start_type == "streamable-http":
        print("正在使用streamable-http方式启动MCP服务器...")
        mcp.run(transport="streamable-http")
    else:
        print("请输入正确的启动方式: stdio 或 sse 或 streamable-http")
        exit(1)
    
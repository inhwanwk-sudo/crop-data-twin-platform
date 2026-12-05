# -*- coding: utf-8 -*-
"""단계 E 배치 E1 와이어프레임 생성: PC 14(+계정 모바일 등 4) 파일. 출력: wf/e1/*.dc.html"""
import json, os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wf", "e1")

PC_IMPORT = ('<dc-import name="_TemplatePC" screen-id="{{screenId}}" title="{{title}}" domain-label="{{domainLabel}}" '
             'purpose="{{purpose}}" entry-path="{{entryPath}}" notice="{{notice}}" filters="{{filters}}" kpis="{{kpis}}" '
             'fields="{{fields}}" columns="{{columns}}" row-actions="{{rowActions}}" action-notes="{{actionNotes}}" '
             'buttons="{{buttons}}" nav-links="{{navLinks}}" role-options="{{roleOptions}}" auth-gate="{{authGate}}" '
             'context="{{context}}" hint-size="1280px,800px">')
MO_IMPORT = ('<dc-import name="_TemplateMobile" screen-id="{{screenId}}" title="{{title}}" purpose="{{purpose}}" '
             'notice="{{notice}}" cards="{{cards}}" fields="{{fields}}" primary-action-label="{{primaryActionLabel}}" '
             'nav-links="{{navLinks}}" context="{{context}}" hint-size="390px,844px">')


def page(sid, title, imp, vals, w, h):
    vals = dict(vals, screenId=sid, title=title)
    body = json.dumps(vals, ensure_ascii=False, indent=2)
    body = "\n".join(("    " + l) if i else l for i, l in enumerate(body.split("\n")))
    return (
        '<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n<title>' + title + '</title>\n'
        '<script src="./support.js"></script>\n</head>\n<body>\n<x-dc>\n' + imp + '\n</dc-import>\n</x-dc>\n'
        '<script type="text/x-dc" data-dc-script data-props=\'{"$preview":{"width":%d,"height":%d}}\'>\n' % (w, h) +
        'class Component extends DCLogic {\n  renderVals() {\n    return ' + body + ';\n  }\n}\n</script>\n</body>\n</html>\n'
    )


def pc(sid, title, **kw):
    base = dict(domainLabel="", purpose="", entryPath="", notice="", filters=[], kpis=[], fields=[], columns=[],
                rowActions=[], actionNotes=[], buttons=[], navLinks=[], roleOptions=[], authGate=False, context={})
    base.update(kw)
    return sid, page(sid, title, PC_IMPORT, base, 1280, 800)


def mo(sid, title, **kw):
    base = dict(purpose="", notice="", cards=[], fields=[], primaryActionLabel="", navLinks=[], context={})
    base.update(kw)
    return sid, page(sid, title, MO_IMPORT, base, 390, 844)


ACC = {"account": "[영농경영계정명]"}
MASTER_NOTE = ["생성은 목록 상단 버튼, 수정과 사용 중지는 행 [더보기]에 있다. 행 클릭은 상세와 변경 이력을 연다",
               "사용 중지·종료는 삭제가 아니다. 과거 기록은 그대로 두고 새 선택 목록에서만 뺀다(ADR-0019, ADR-0057)"]
FILES = []

# ---- 공통 (헤더 없음) ----
FILES.append(pc("SCR-COMMON-01", "로그인", domainLabel="공통",
    purpose="휴대폰번호와 비밀번호로 인증한다(ADR-0020). 인증 전 화면이라 헤더와 메뉴가 없다.",
    entryPath="앱·웹 최초 진입", notice="인증 실패 시 일반 문구만 표시한다(계정 존재 여부를 드러내지 않음).",
    fields=[{"label": "휴대폰번호", "type": "010-XXXX-XXXX", "required": True, "rule": "API: phone_number"},
            {"label": "비밀번호", "type": "8자 이상", "required": True, "rule": "API: password"}],
    buttons=[{"label": "로그인", "primary": True}],
    navLinks=[{"label": "SCR-ACCOUNT-01 (회원가입)", "target": "SCR-ACCOUNT-01.dc.html"}],
    authGate=True))
FILES.append(mo("SCR-COMMON-01-M", "로그인 (모바일)",
    purpose="휴대폰번호와 비밀번호로 인증한다. FIELD_WORKER 등 모바일 전용 사용자의 진입점. 헤더 없음.",
    notice="인증 실패 시 일반 문구만 표시한다. 오프라인에서는 로그인할 수 없다는 안내를 보인다.",
    fields=[{"label": "휴대폰번호", "type": "010-XXXX-XXXX", "required": True, "rule": "API: phone_number"},
            {"label": "비밀번호", "type": "8자 이상", "required": True, "rule": "API: password"}],
    primaryActionLabel="로그인", navLinks=[{"label": "SCR-HOME-M-01", "target": "SCR-HOME-M-01.dc.html"}]))

# ---- 알림 (헤더 없음 · 알림 설정은 계정명만) ----
FILES.append(pc("SCR-NOTIF-01", "알림함", domainLabel="홈 · 알림(공통)",
    purpose="미진행 작업 알림과 시장위험 알림을 한 목록에서 보고, 알림을 눌러 해당 업무 화면으로 이동한다(ADR-0052).",
    entryPath="홈 > 알림", notice="",
    columns=[{"label": "유형", "sample": "미진행 작업", "samples": ["미진행 작업", "시장위험(높음)", "미진행 작업"]},
             {"label": "메시지", "sample": "2번 필지 방제 지연", "samples": ["2번 필지 방제 지연", "양파 시장가가 원가보다 18% 낮음", "1번 필지 이앙 계획 미진행"]},
             {"label": "시각", "sample": "10분 전", "samples": ["10분 전", "1시간 전", "어제"]},
             {"label": "읽음", "sample": "●", "samples": ["●", "●", "○"]}],
    rowActions=[{"label": "알림 열기", "main": True, "hint": "알림 열기 — 읽음 처리 후 대상 화면으로 이동"}],
    actionNotes=["알림 열기는 읽음 처리 후 대상 화면으로 이동한다",
                 "시장위험 알림은 PC에서 SCR-RISK-01, 모바일에서 SCR-RISK-M-01로 이동한다",
                 "본인 알림만 보인다"],
    buttons=[{"label": "모두 읽음"}],
    navLinks=[{"label": "SCR-PLAN-01", "target": "SCR-PLAN-01.dc.html"},
              {"label": "SCR-RISK-01", "target": "SCR-RISK-01.dc.html"}]))
FILES.append(mo("SCR-NOTIF-01-M", "알림함 (모바일)",
    purpose="미진행 작업 알림과 시장위험 알림을 한 목록에서 확인한다. 알림을 누르면 읽음 처리 후 해당 화면으로 간다.",
    notice="읽지 않은 알림은 굵게 표시한다. 오프라인이면 마지막으로 받은 목록을 보인다.",
    cards=[{"label": "미진행 작업: 2번 필지 방제 지연", "warn": True},
           {"label": "시장위험(높음): 양파 시장가 하락", "warn": True},
           {"label": "1번 필지 이앙 계획 미진행"}],
    navLinks=[{"label": "SCR-PLAN-01", "target": "SCR-PLAN-01.dc.html"},
              {"label": "SCR-RISK-M-01", "target": "SCR-RISK-M-01.dc.html"},
              {"label": "SCR-NOTIF-M-02 (푸시 설정)", "target": "SCR-NOTIF-M-02.dc.html"}]))
FILES.append(mo("SCR-NOTIF-M-02", "푸시 알림 설정 (모바일)",
    purpose="이 기기의 푸시 알림 구독을 켜거나 끈다. 본인 기기 설정이며 업무 기록이 아니다.",
    notice="브라우저 권한이 거부되어 있으면 설정 안내를 보인다. 등록 실패 시 재시도한다.",
    cards=[{"label": "푸시 알림 받기: 켜짐"}, {"label": "이 기기 · Chrome / Android · 구독 중"}],
    primaryActionLabel="알림 받기 끄기", navLinks=[{"label": "SCR-NOTIF-01", "target": "SCR-NOTIF-01.dc.html"}],
    context=ACC))

# ---- 기준정보 (헤더 없음) ----
FILES.append(pc("SCR-MASTER-01", "기준정보 코드 관리", domainLabel="DOM-01 기준정보",
    purpose="대분류(code_category)와 상세코드(code_detail)를 등록하고 수정한다. 과거 기록에는 영향을 주지 않는다.",
    entryPath="관리 > 기준정보",
    fields=[{"label": "코드 대분류", "type": "선택형", "required": True, "rule": "API: category_group"},
            {"label": "상세코드", "type": "문자열, 생성 후 불변", "required": True, "rule": "API: detail_code"},
            {"label": "상세코드명", "type": "문자열", "required": True, "rule": "API: detail_name"},
            {"label": "사용 여부", "type": "사용 중 / 사용 중지", "rule": "API: is_active"}],
    columns=[{"label": "코드", "sample": "TRACTOR", "samples": ["TRACTOR", "TRANSPLANTER", "SPRAYER"]}, {"label": "명칭", "sample": "트랙터", "samples": ["트랙터", "이앙기", "방제기"]}, {"label": "대분류", "sample": "장비"},
             {"label": "상태", "sample": "사용 중", "samples": ["사용 중", "사용 중", "사용 중지"]}],
    rowActions=[{"label": "수정", "main": True, "hint": "수정 — 사유 입력, 변경 이력 남김"},
                {"label": "사용 중지·종료", "hint": "사용 중지 — 사유 필수, 삭제 아님", "disabledRows": [2], "rowTips": {"2": "이미 사용 중지"}}],
    buttons=[{"label": "추가", "primary": True}], actionNotes=MASTER_NOTE))
FILES.append(pc("SCR-MASTER-02", "작물/품종 관리", domainLabel="DOM-01 기준정보",
    purpose="작물 마스터와 품종을 등록하고 수정한다. 사용 중인 작물·품종의 과거 기록은 바뀌지 않는다.",
    entryPath="관리 > 기준정보",
    fields=[{"label": "작물코드", "type": "RICE / ONION / GARLIC 등", "required": True, "rule": "API: crop_code"},
            {"label": "품종코드", "type": "문자열", "required": True, "rule": "API: variety_code"},
            {"label": "신뢰등급", "type": "A / B / C", "rule": "API: confidence_level"}],
    columns=[{"label": "작물", "sample": "벼", "samples": ["벼", "양파", "마늘"]}, {"label": "품종", "sample": "신동진", "samples": ["신동진", "[품종명 2]", "[품종명 3]"]}, {"label": "신뢰등급", "sample": "A"},
             {"label": "상태", "sample": "사용 중", "samples": ["사용 중", "사용 중", "사용 중지"]}],
    rowActions=[{"label": "수정", "main": True, "hint": "수정 — 사유 입력, 변경 이력 남김"},
                {"label": "사용 중지·종료", "hint": "작물: 사용 종료(DDL 3) / 품종: 사용 중지", "disabledRows": [1],
                 "rowTips": {"1": "사용 중인 작형이 있어 종료 불가"}}],
    buttons=[{"label": "추가", "primary": True}], actionNotes=MASTER_NOTE))
FILES.append(pc("SCR-MASTER-03", "표준작업코드 관리", domainLabel="DOM-01 기준정보",
    purpose="표준 작업코드(작업영역 15종, 상세 28종)를 등록하고 수정한다.",
    entryPath="관리 > 기준정보",
    fields=[{"label": "작업코드", "type": "문자열, 유일값", "required": True, "rule": "API: work_code"},
            {"label": "작업영역", "type": "선택형", "required": True, "rule": "API: work_area_detail_id"},
            {"label": "작업명", "type": "문자열", "required": True, "rule": "API: work_name"}],
    columns=[{"label": "작업코드", "sample": "TRANSPLANT-01"}, {"label": "작업영역", "sample": "이앙"}, {"label": "작업명", "sample": "기계이앙"},
             {"label": "상태", "sample": "사용 중", "samples": ["사용 중", "사용 중", "사용 중지"]}],
    rowActions=[{"label": "수정", "main": True, "hint": "수정 — 사유 입력, 변경 이력 남김"},
                {"label": "사용 중지·종료", "hint": "사용 중지 — 사유 필수(is_active=false), 삭제 아님", "disabledRows": [2],
                 "rowTips": {"2": "이미 사용 중지"}}],
    buttons=[{"label": "추가", "primary": True}], actionNotes=MASTER_NOTE))
FILES.append(pc("SCR-MASTER-04", "외부데이터 소스 관리", domainLabel="DOM-01 기준정보 · DOM-20",
    purpose="외부 공공데이터 출처와 라이선스 조건을 등록하고 검토 상태를 관리한다. 사용 금지 출처는 시장위험 입력 목록에서 빠진다.",
    entryPath="관리 > 외부데이터",
    fields=[{"label": "제공기관", "type": "문자열", "required": True, "rule": "API: source_org"},
            {"label": "데이터명", "type": "문자열", "required": True, "rule": "API: source_name"},
            {"label": "라이선스 유형", "type": "문자열", "rule": "API: license_type"},
            {"label": "확인일", "type": "날짜", "required": True, "rule": "API: checked_at"},
            {"label": "제한사항", "type": "문자열", "required": True, "rule": "API: restriction_note"},
            {"label": "검토 상태", "type": "PENDING_REVIEW / RESTRICTED_USE / APPROVED / PROHIBITED", "required": True, "rule": "API: review_status"}],
    columns=[{"label": "기관", "sample": "[제공기관]"}, {"label": "데이터명", "sample": "[데이터명]"},
             {"label": "라이선스", "sample": "[라이선스]"},
             {"label": "검토 상태", "sample": "제한 사용", "samples": ["제한 사용", "승인", "사용 금지"]}],
    rowActions=[{"label": "수정", "main": True, "hint": "수정 — 검토 상태 변경, 사유 입력"},
                {"label": "사용 중지·종료", "hint": "사용 금지(PROHIBITED) — 사유 필수, 삭제 아님", "disabledRows": [2],
                 "rowTips": {"2": "이미 사용 금지"}}],
    buttons=[{"label": "추가", "primary": True}],
    actionNotes=MASTER_NOTE + ["출처 이름과 라이선스 표기는 등록된 출처 정보만 쓴다. 미확인 출처를 화면 예시로 쓰지 않는다(DATA_SOURCE_LICENSE_POLICY)"]))

# ---- 계정·권한 (헤더 없음) ----
FILES.append(pc("SCR-ACCOUNT-01", "영농경영계정 등록·가입", domainLabel="DOM-19 인증·권한·감사",
    purpose="신규 사용자가 영농경영계정을 처음 만든다. 생성자는 FARM_OWNER가 된다. PC 전용(2026-09-28 확정).",
    entryPath="로그인 화면 > 회원가입", notice="가입 후 자격 검증 화면(SCR-ACCOUNT-02)으로 이어진다.",
    fields=[{"label": "영농경영체명", "type": "문자열", "required": True, "rule": "API: business_name"},
            {"label": "경영체 유형", "type": "5종 선택형", "required": True, "rule": "API: business_type"}],
    buttons=[{"label": "가입", "primary": True}],
    navLinks=[{"label": "SCR-ACCOUNT-02", "target": "SCR-ACCOUNT-02.dc.html"}], authGate=True))
FILES.append(pc("SCR-ACCOUNT-02", "계정정보·자격검증 관리", domainLabel="DOM-19 인증·권한·감사",
    purpose="계정 정보를 관리하고, 자격 검증을 제출·승인하며, 준비 계정을 정식 계정으로 전환한다.",
    entryPath="관리 > 영농경영계정",
    notice="주민등록번호 등 외부 식별번호는 제출 즉시 마스킹 저장하고, 내부 키로 쓰지 않는다(ADR-0030).",
    fields=[{"label": "검증 유형", "type": "5종 선택형", "required": True, "rule": "API: verification_type"},
            {"label": "외부 식별번호", "type": "제출 즉시 마스킹 저장", "required": True, "rule": "API: external_id_value"}],
    buttons=[{"label": "정보 저장", "primary": True}, {"label": "검증 제출"}, {"label": "정식 계정 전환 (준비 계정만)"}],
    actionNotes=["정보 수정은 ACCOUNT_MANAGE, 검증 제출은 ACCOUNT_VERIFY, 전환은 ACCOUNT_CONVERT 권한이 필요하다",
                 "전환 후에는 되돌리지 않는다", "승인 대기 중에는 검증 정보 수정이 막힌다"],
    navLinks=[{"label": "SCR-ACCOUNT-03", "target": "SCR-ACCOUNT-03.dc.html"}]))
FILES.append(pc("SCR-ACCOUNT-03", "사용자 초대 관리", domainLabel="DOM-19 인증·권한·감사",
    purpose="새 사용자를 휴대폰번호와 역할로 초대한다. 초대 수락은 받은 사람이 SCR-ACCOUNT-04에서 한다.",
    entryPath="관리 > 사용자 초대", notice="초대하는 사람의 권한을 넘는 역할은 부여할 수 없다.",
    fields=[{"label": "초대 휴대폰번호", "type": "010-XXXX-XXXX", "required": True, "rule": "API: invited_phone_number"},
            {"label": "부여 역할", "type": "7종 RBAC 역할", "required": True, "rule": "API: invited_role_code"}],
    columns=[{"label": "휴대폰번호", "sample": "010-****-1234"}, {"label": "역할", "sample": "FIELD_WORKER"},
             {"label": "상태", "sample": "대기", "samples": ["대기", "수락", "취소"]}],
    rowActions=[{"label": "초대 취소", "main": True, "hint": "초대 취소 — 사유 필수, 회수(CANCELLED)",
                 "disabledRows": [1, 2], "rowTips": {"1": "이미 수락됨", "2": "이미 취소됨"}}],
    buttons=[{"label": "초대 보내기", "primary": True}],
    actionNotes=["초대 정보는 수정하지 않는다. 잘못 보냈으면 취소 후 다시 보낸다", "같은 번호에 대기 중인 초대가 있으면 409"],
    navLinks=[{"label": "SCR-ACCOUNT-04 (수락 화면)", "target": "SCR-ACCOUNT-04.dc.html"}]))
FILES.append(pc("SCR-ACCOUNT-04", "초대 수락", domainLabel="DOM-19 인증·권한·감사",
    purpose="초대받은 사용자가 소속 영농경영계정을 수락한다. 본인 인증 후 본인 초대만 처리한다.",
    entryPath="초대 링크 / 알림함",
    notice="만료된 초대: '초대가 만료되었습니다' / 회수된 초대: '발송자가 초대를 취소했습니다'",
    buttons=[{"label": "수락", "primary": True}, {"label": "거절"}], authGate=True))
FILES.append(mo("SCR-ACCOUNT-04-M", "초대 수락 (모바일)",
    purpose="초대받은 사용자가 소속을 수락한다. PC와 같은 흐름이다.",
    notice="만료·회수된 초대는 안내 문구만 보인다.",
    cards=[{"label": "[영농경영계정명] · FIELD_WORKER로 초대됨"}, {"label": "초대 대기"}],
    primaryActionLabel="수락"))
FILES.append(pc("SCR-AUTHROLE-01", "역할·권한 관리", domainLabel="DOM-19 인증·권한·감사",
    purpose="사용자에게 역할을 부여하고 회수한다. 역할별 Permission·Data Scope 매핑을 조회한다(FARM_OWNER·SYS_ADMIN).",
    entryPath="관리 > 사용자·권한",
    notice="역할 변경은 감사 기록(audit_log)에 남는다. 대표 역할은 회수할 수 없다(최소 1명 대표 보장).",
    fields=[{"label": "역할", "type": "7종 RBAC 역할", "required": True, "rule": "API: role_code"},
            {"label": "데이터 범위", "type": "선택형", "rule": "API: data_scope"}],
    columns=[{"label": "사용자", "sample": "이작업"}, {"label": "역할", "sample": "FIELD_WORKER"},
             {"label": "데이터 범위", "sample": "ASSIGNED_FIELDS"},
             {"label": "상태", "sample": "부여됨", "samples": ["부여됨", "회수됨", "부여됨(대표)"]}],
    rowActions=[{"label": "역할 회수", "hint": "역할 회수 — 사유 필수, 회수 시각 기록",
                 "disabledRows": [1, 2], "rowTips": {"1": "이미 회수됨", "2": "대표 역할은 회수할 수 없음"}}],
    buttons=[{"label": "역할 부여", "primary": True}], roleOptions=["FARM_OWNER", "SYS_ADMIN"]))

# ---- 마감 (작형 필터 선택 시 헤더. 기본은 계정명만) ----
FILES.append(pc("SCR-CLOSE-01", "월·시즌 마감 처리", domainLabel="DOM-19 인증·권한·감사",
    purpose="월 또는 작형(시즌) 기록을 마감해 수정을 잠근다(ADR-0043).",
    entryPath="관리 > 마감",
    notice="월 마감은 작형을 고르지 않는다. 시즌 마감은 작형 상태가 SETTLED여야 한다. 마감 실행 전 영향 설명을 확인 창에 보인다.",
    fields=[{"label": "마감 연월", "type": "YYYY-MM (월 마감 시 필수)", "rule": "API: period_year_month"},
            {"label": "마감 유형", "type": "MONTHLY_CLOSE / SEASON_CLOSE", "required": True, "rule": "API: close_type"}],
    columns=[{"label": "대상", "sample": "2027-10", "samples": ["2027-10", "2027-09", "2027-08"]},
             {"label": "유형", "sample": "월 마감", "samples": ["월 마감", "월 마감", "월 마감"]},
             {"label": "상태", "sample": "마감", "samples": ["미마감", "마감", "마감"]}],
    buttons=[{"label": "월 마감 실행", "primary": True}, {"label": "시즌 마감 실행 (작형 선택)"}],
    actionNotes=["이미 마감된 기간은 실행이 비활성이다. 재오픈은 SCR-CLOSE-02에서 요청한다",
                 "시즌 마감 실행은 FARM_OWNER 확인이 필요하다(대표자 권한 정책, ADR-0054)",
                 "월 마감은 농장 단위로 실행한다(ADR-0069). 같은 연월의 농장 내 모든 작형의 작업·투입·비용·판매·입금 기록과 판매일 기준 정산 확정·취소가 잠긴다(ADR-0070, ADR-0073)"],
    navLinks=[{"label": "SCR-CLOSE-02", "target": "SCR-CLOSE-02.dc.html"}]))
FILES.append(pc("SCR-CLOSE-02", "마감 재오픈 요청·승인", domainLabel="DOM-19 인증·권한·감사",
    purpose="마감된 기간을 사유와 대표자 승인 아래 다시 연다(FR-AUTH-22).",
    entryPath="관리 > 마감 > 재오픈",
    notice="재오픈 요청을 반려하거나 취소하는 기능은 두지 않는다(2026-09-30 확정). 승인하면 재오픈 시각과 승인자가 기록된다.",
    fields=[{"label": "재오픈 사유", "type": "문자열", "required": True, "rule": "API: reason"}],
    columns=[{"label": "대상", "sample": "2027-09", "samples": ["2027-09", "2027-08", "2027-07"]},
             {"label": "요청자", "sample": "김관리", "samples": ["김관리", "김관리", "-"]},
             {"label": "사유", "sample": "입금 누락 정정", "samples": ["입금 누락 정정", "단가 정정", "-"]},
             {"label": "상태", "sample": "승인 대기", "samples": ["승인 대기", "재오픈됨", "마감됨"]}],
    rowActions=[{"label": "재오픈 승인", "main": True, "hiddenFor": ["FARM_MANAGER"],
                 "hint": "재오픈 승인 — FARM_OWNER만. 승인 시 재오픈 시각 기록",
                 "disabledRows": [1, 2], "rowTips": {"1": "이미 재오픈됨", "2": "재오픈 요청 없음"}}],
    buttons=[{"label": "재오픈 요청 작성"}],
    actionNotes=["요청 작성은 FARM_MANAGER 이상, 승인은 CLOSE_PERIOD_REOPEN 권한(FARM_OWNER)이다",
                 "재오픈 후 기록은 해당 화면에서 정정하고 다시 마감한다"],
    navLinks=[{"label": "SCR-CLOSE-01", "target": "SCR-CLOSE-01.dc.html"}],
    roleOptions=["FARM_OWNER", "FARM_MANAGER"]))

os.makedirs(OUT, exist_ok=True)
for sid, html in FILES:
    open(os.path.join(OUT, sid + ".dc.html"), "w", encoding="utf-8").write(html)
print(len(FILES), "files:", ", ".join(s for s, _ in FILES))

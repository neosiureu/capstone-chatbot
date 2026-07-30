from typing import Any, Text, Dict, List
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet
from typing import List, Text, Dict, Any
import gspread
import os

from oauth2client.service_account import ServiceAccountCredentials

class ActionProvideClassroom(Action):
    def name(self) -> Text:
        return "action_provide_classroom"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:

        subject = tracker.get_slot("subject")
        professor_input = tracker.get_slot("professor_name")
        last_subject = tracker.get_slot("last_subject")

        if not subject:
            dispatcher.utter_message(text="과목명을 이해하지 못했어요.")
            return []

        return_slots = []
        if last_subject != subject:
            # 과목명이 바뀌었으면 교수명 초기화
            return_slots.append(SlotSet("professor_name", None))

        return_slots.append(SlotSet("last_subject", subject))

        try:
            # 구글 시트 인증
            current_dir = os.path.dirname(os.path.abspath(__file__))
            json_path = os.path.join(current_dir, "eng-district-458211-f2-615143a7e8d0.json")
            scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
            creds = ServiceAccountCredentials.from_json_keyfile_name(json_path, scope)
            client = gspread.authorize(creds)

            # 시트 열기
            sheet = client.open_by_key("1hKNuuD6D7OOLv-ElIkF0yVrFoP5ZHKUQxMY9s4lkiiw").worksheet("동국대강좌2025_20250317")
            records = sheet.get_all_records()

            # 과목명으로 필터링
            matching_rows = [row for row in records if row.get("교과목명", "").strip() == subject.strip()]

            if not matching_rows:
                dispatcher.utter_message(text=f"{subject} 과목의 강의실 정보를 찾을 수 없습니다.")
                return return_slots

            professors = list(set(row.get("담당교원", "미지정") for row in matching_rows if row.get("담당교원", "").strip()))

            # 여러 명일 때 교수명을 묻는다
            if len(professors) > 1 and not professor_input:
                profs = " / ".join(professors)
                dispatcher.utter_message(text=f"'{subject}' 과목은 여러 교수님이 담당합니다. 누구 수업인지 말씀해주세요. ({profs})")
                return return_slots

            # 교수명이 하나일 경우 자동 설정
            if len(professors) == 1 and not professor_input:
                professor_input = professors[0]

            if professor_input:
                matching_rows = [
                    row for row in matching_rows
                    if row.get("담당교원", "").strip() == professor_input.strip()
                ]
                if not matching_rows:
                    dispatcher.utter_message(text=f"'{subject}' 과목 중 '{professor_input}' 교수님의 강의실 정보를 찾을 수 없습니다.")
                    return return_slots

            # 결과 출력
            for row in matching_rows:
                professor = row.get("담당교원", "정보 없음")
                code = row.get("학수강좌번호", "정보 없음")
                location = row.get("강의실", "강의실 정보 없음")
                dispatcher.utter_message(
                    text=f"📘 과목명: {subject}\n👩‍🏫 담당교원: {professor}\n🆔 학수강좌번호: {code}\n🏫 강의실: {location}"
                )

        except Exception as e:
            dispatcher.utter_message(text="강의실 정보를 불러오는 중 오류가 발생했습니다.")
            dispatcher.utter_message(text=f"(에러 내용: {str(e)})")

        return return_slots



class ActionProvideGraduationRequirement(Action):
    def name(self) -> Text:
        return "action_provide_graduation_requirement"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:

        department = tracker.get_slot("department")
        entrance_year = tracker.get_slot("entrance_year")

        if not department or not entrance_year:
            dispatcher.utter_message(text="학과명이나 입학년도가 비어 있습니다.")
            return []

        try:
            import gspread
            from oauth2client.service_account import ServiceAccountCredentials
            import os

            scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
            current_dir = os.path.dirname(os.path.abspath(__file__))
            json_path = os.path.join(current_dir, "eng-district-458211-f2-615143a7e8d0.json")
            creds = ServiceAccountCredentials.from_json_keyfile_name(json_path, scope)
            client = gspread.authorize(creds)

            spreadsheet_keys = {
                "2025": "13oTiNEHc2sdmp4MlvtDz-FNyZq9wVUspBaTFwJCTCL4",
                "2024": "1vv5c9vkdoUsXXsf8KmOk-gQsVLWje_GsXUV2Dpreag4",
                "2023": "1f4G0QGcgKHqDzf4pVY6XvY8HW4JMD8ClyugGFJQlp08",
                "2022": "1ulhSOJJPGu3Pt38Q-MIWET96DdBvt4lxKaFjQwMXK8U"
            }

            spreadsheet_key = spreadsheet_keys.get(entrance_year)
            if not spreadsheet_key:
                dispatcher.utter_message(text=f"{entrance_year}학번에 대한 졸업요건 정보는 아직 제공되지 않습니다.")
                return []

            spreadsheet = client.open_by_key(spreadsheet_key)

            responses = []
            for postfix in ["", "_심화과정"]:
                sheet_name = f"졸업기준_{department.strip()}{postfix}"
                try:
                    sheet = spreadsheet.worksheet(sheet_name)
                    data = sheet.get_all_values()

                    if not data or all([all(cell.strip() == "" for cell in row) for row in data]):
                        responses.append(f"⚠️ '{sheet_name}' 시트가 비어 있거나 내용이 없습니다.")
                        continue

                    title = f"{department} ({entrance_year}학번) 졸업요건" + (" (심화과정)" if postfix else "")
                    response = f"📄 {title}\n"

                    a7 = data[6][0].strip() if len(data) > 6 and len(data[6]) > 0 else ""

                    if a7 == "기타 졸업 요건":
                        b6 = data[5][1] if len(data[5]) > 1 else ""
                        c6 = data[5][2] if len(data[5]) > 2 else ""
                        d6 = data[5][3] if len(data[5]) > 3 else ""
                        e6 = data[5][4] if len(data[5]) > 4 else ""
                        f6 = data[5][5] if len(data[5]) > 5 else ""
                        g6 = data[5][6] if len(data[5]) > 6 else ""
                        a8 = data[7][0] if len(data) > 7 else ""

                        response += (
                            f"교양: 공통 교양 -> {b6} , 학문 기초 -> {c6}\n"
                            f"전공: 단일 전공자 -> {d6} , 복수 전공자 -> {e6} , 복수 전공 -> {f6}\n"
                            f"총 취득 학점: {g6}\n"
                            f"기타졸업요건: {a8}"
                        )
                    else:
                        b6 = data[5][1] if len(data[5]) > 1 else ""
                        c6 = data[5][2] if len(data[5]) > 2 else ""
                        d6 = data[5][3] if len(data[5]) > 3 else ""
                        e6 = data[5][4] if len(data[5]) > 4 else ""
                        f6 = data[5][5] if len(data[5]) > 5 else ""
                        g6 = data[5][6] if len(data[5]) > 6 else ""
                        a9 = data[8][0] if len(data) > 8 else ""

                        response += (
                            f"교양: 공통 교양 -> {b6} {a7}, 학문 기초 -> {c6}\n"
                            f"전공: 단일 전공자 -> {d6} , 복수 전공자 -> {e6} , 복수 전공 -> {f6}\n"
                            f"총 취득 학점: {g6}\n"
                            f"기타졸업요건: {a9}"
                        )

                    responses.append(response)

                except gspread.exceptions.WorksheetNotFound:
                    if postfix == "":
                        dispatcher.utter_message(text=f"❌ '{sheet_name}' 시트를 찾을 수 없습니다.")
                        return []
                    continue

            for res in responses:
                dispatcher.utter_message(text=res)

        except Exception as e:
            dispatcher.utter_message(text="⚠️ 졸업요건 정보를 불러오는 중 오류가 발생했습니다.")
            dispatcher.utter_message(text=f"(에러 내용: {str(e)})")

        return []



class ActionProvideSubjectInfo(Action):
    def name(self) -> Text:
        return "action_provide_subject_info"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:

        subject = tracker.get_slot("subject")
        if not subject:
            dispatcher.utter_message(text="어떤 과목인지 잘 모르겠어요. 다시 입력해주세요.")
            return []

        try:
            import gspread
            from oauth2client.service_account import ServiceAccountCredentials
            import os

            current_dir = os.path.dirname(os.path.abspath(__file__))
            json_path = os.path.join(current_dir, "eng-district-458211-f2-615143a7e8d0.json")

            scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
            creds = ServiceAccountCredentials.from_json_keyfile_name(json_path, scope)
            client = gspread.authorize(creds)

            spreadsheet = client.open_by_key("1QZnVgxPPr5ietvS0UTbhswTnX5H5B_oJsero8tU_U3s")
            sheet = spreadsheet.worksheet("Sheet1")
            records = sheet.get_all_records()

            matched_rows = []
            for row in records:
                title = str(row.get("titleFullName", "")).strip()
                desc = str(row.get("desc_kr", "")).strip()
                code = str(row.get("code", "")).strip()

                if subject.strip() in title and desc:
                    matched_rows.append((title, code, desc))

            if matched_rows:
                msg_lines = [f"📘 '{subject}' 과목 정보입니다:\n"]
                for title, code, desc in matched_rows:
                    msg_lines.append(f"과목명: {title}\n과목코드: {code}\n설명: {desc}\n")
                response = "\n".join(msg_lines)
            else:
                response = f"'{subject}' 과목에 대한 정보를 찾을 수 없습니다."

            dispatcher.utter_message(text=response)

        except Exception as e:
            dispatcher.utter_message(text="과목 정보를 불러오는 중 오류가 발생했습니다.")
            dispatcher.utter_message(text=f"(에러 내용: {str(e)})")

        return []

    
class ActionProvideLibrarySeat(Action):
    def name(self) -> Text:
        return "action_provide_library_seat"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:

        lib_name = tracker.get_slot("LibNAME")
        if not lib_name:
            dispatcher.utter_message(text="어떤 도서관인지 잘 모르겠어요. 다시 말씀해주세요.")
            return []

        try:
            import gspread
            from oauth2client.service_account import ServiceAccountCredentials
            import os

            current_dir = os.path.dirname(os.path.abspath(__file__))
            json_path = os.path.join(current_dir, "eng-district-458211-f2-615143a7e8d0.json")

            scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
            creds = ServiceAccountCredentials.from_json_keyfile_name(json_path, scope)
            client = gspread.authorize(creds)

            spreadsheet = client.open_by_key("1RZWsHqvxNKqfkHIKpzJ09Ij38IyyZdj58Je8yyb-dN0")
            sheet = spreadsheet.sheet1 

            records = sheet.get_all_records()

            # 느슨한 비교 적용
            user_input = lib_name.strip().lower().replace(" ", "")
            match = next(
                (
                    row for row in records
                    if row.get("공간", "").strip().lower().replace(" ", "") in user_input
                ),
                None
            )

            if match:
                remain = match.get("남은", "정보 없음")
                total = match.get("전체", "정보 없음")
                time = match.get("크롤링시각", "시간 정보 없음")
                dispatcher.utter_message(text=f"{time} 기준 {lib_name}의 {total}좌석 중 {remain}좌석이 있습니다.")
            else:
                dispatcher.utter_message(text=f"{lib_name} 도서관 정보를 찾을 수 없습니다.")

        except Exception as e:
            dispatcher.utter_message(text="도서관 좌석 정보를 불러오는 중 오류가 발생했습니다.")
            dispatcher.utter_message(text=f"(에러 내용: {str(e)})")

        return []
class ActionProvideMeal(Action):
    def name(self) -> Text:
        return "action_provide_meal"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> List[Dict[Text, Any]]:

        import datetime
        import gspread
        from oauth2client.service_account import ServiceAccountCredentials
        import os

        place = tracker.get_slot("place")
        date_str = tracker.get_slot("date")

        if not place:
            dispatcher.utter_message(text="어느 층의 식단이 궁금한지 말씀해주세요.")
            return []

        today = datetime.datetime.now()
        if not date_str or "오늘" in date_str:
            target_date = today
        else:
            try:
                cleaned = date_str.replace("월", "").replace("일", "").strip()
                parts = cleaned.split()
                if len(parts) != 2:
                    raise ValueError("형식 오류")
                month, day = map(int, parts)
                target_date = datetime.datetime(today.year, month, day)
            except Exception as e:
                dispatcher.utter_message(text=f"날짜를 인식하지 못했어요. 예: 6월 16일\n(에러: {str(e)})")
                return []

        weekday_map = ['월', '화', '수', '목', '금', '토', '일']
        weekday_index = target_date.weekday()
        day_of_week = weekday_map[weekday_index]
        date_key = f"{day_of_week}{target_date.month:02d}월 {target_date.day:02d}일"

        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            json_path = os.path.join(current_dir, "eng-district-458211-f2-615143a7e8d0.json")

            scope = [
                "https://spreadsheets.google.com/feeds",
                "https://www.googleapis.com/auth/drive",
            ]
            creds = ServiceAccountCredentials.from_json_keyfile_name(json_path, scope)
            client = gspread.authorize(creds)

            sheet_map = {
                "상록원 1층": "상록원1층_요일별식단_테이블파싱",
                "상록원 2층": "상록원2층_요일별식단_테이블파싱",
                "상록원 3층": "상록원3층_요일별식단_테이블파싱",
            }

            if place not in sheet_map:
                dispatcher.utter_message(text="상록원 1~3층 중에서 말씀해 주세요.")
                return []

            sheet = client.open_by_key("1BF9QLXUzCsfPFDm_c48JFzzwAmKRga0Lieb3hKPZPzs")\
                          .worksheet(sheet_map[place])
            data = sheet.get_all_values()

            if place == "상록원 1층":
                header_row = [cell.strip() for cell in data[1][1:8]]  # B열~H열만 검색

                if date_key not in header_row:
                    dispatcher.utter_message(text=f"{date_key} 날짜의 식단 정보가 없습니다.")
                    return []

                relative_index = header_row.index(date_key)
                date_col_index = relative_index+1  # 실제 열 인덱스

                menu1 = data[3][date_col_index] if len(data[3]) > date_col_index else "정보 없음"
                menu2 = data[4][date_col_index] if len(data[4]) > date_col_index else "정보 없음"
                msg = (
                    f"{target_date.month}월 {target_date.day}일 {place} 식당정보입니다.\n"
                    f"메뉴1: {menu1}\n"
                    f"메뉴2: {menu2}"
                )

            elif place == "상록원 2층":
                header_row = [cell.strip() for cell in data[1][3:]]
                if date_key not in header_row:
                    dispatcher.utter_message(text=f"{date_key} 날짜의 식단 정보가 없습니다.")
                    return []

                date_col_index = header_row.index(date_key) + 3
                labels = [
                    "백반코너 중식", "백반코너 석식",
                    "일품코너 중식", "일품코너 석식",
                    "양식코너 중식", "양식코너 석식",
                    "뚝배기코너 중식", "뚝배기코너 석식"
                ]
                rows = data[3:11]
                msg_lines = [f"{target_date.month}월 {target_date.day}일 {place} 식당정보입니다."]
                for label, row in zip(labels, rows):
                    cell = row[date_col_index] if len(row) > date_col_index else "정보 없음"
                    msg_lines.append(f"{label}: {cell}")
                msg = "\n".join(msg_lines)

            elif place == "상록원 3층":
                header_row = [cell.strip() for cell in data[1][3:]]
                if date_key not in header_row:
                    dispatcher.utter_message(text=f"{date_key} 날짜의 식단 정보가 없습니다.")
                    return []

                date_col_index = header_row.index(date_key) + 3
                labels = ["집밥 중식", "집밥 석식", "한그릇 중식", "한그릇 석식"]
                rows = data[3:7]
                msg_lines = [f"{target_date.month}월 {target_date.day}일 {place} 식당정보입니다."]
                for label, row in zip(labels, rows):
                    cell = row[date_col_index] if len(row) > date_col_index else "정보 없음"
                    msg_lines.append(f"{label}: {cell}")
                msg = "\n".join(msg_lines)

            dispatcher.utter_message(text=msg)

        except Exception as e:
            dispatcher.utter_message(text="식단 정보를 불러오는 중 오류가 발생했습니다.")
            dispatcher.utter_message(text=f"(에러 내용: {str(e)})")
        print(f"data[4][{date_col_index}]: '{data[4][date_col_index]}'")
        print(f"data[5][{date_col_index}]: '{data[5][date_col_index]}'")
        print("header_row:", header_row)
        print("date_key:", date_key)
        print("matching index:", header_row.index(date_key) if date_key in header_row else "Not Found")



        return []





SCHEDULE_SYNONYMS = {
    "개강": "개강",
    "개학": "개강",
    "방학 끝": "개강",  
    "수강정정": "학부 수강신청 확인 및 정정",
    "대학원 수강정정": "대학원 수강신청 확인 및 정정",
    "휴학": [
   "2025학년도 1학기 휴학 신청(2차)",
       "2025학년도 1학기 휴학 신청(3차)",
   "2025학년도 2학기 휴학 신청(1차)",
   "2025학년도 2학기 휴학 신청(2차)",
   "2025학년도 2학기 휴학 신청(3차)",
   "2026학년도 1학기 휴학 신청(1차)"
     ],
    "휴학신청": [
   "2025학년도 1학기 휴학 신청(2차)",
       "2025학년도 1학기 휴학 신청(3차)",
   "2025학년도 2학기 휴학 신청(1차)",
   "2025학년도 2학기 휴학 신청(2차)",
   "2025학년도 2학기 휴학 신청(3차)",
   "2026학년도 1학기 휴학 신청(1차)"
     ], 
    "외국어 시험": [
   "대학원 외국어(영어, 한국어)시험일",
   "대학원 외국어(영어, 한국어)시험 접수"
    ],
    "학점포기": "취득교과목 학점포기 신청",
    "포기": "취득교과목 학점포기 신청",
    "OT": "2025학년도 1학기 학교현장실습 오리엔테이션",
    "오티": "2025학년도 1학기 학교현장실습 오리엔테이션",
    "학위청구논문": "대학원 학위청구논문 초록신청",
    "학위청구": "대학원 학위청구논문 초록신청",
    "대학원 학위청구": "대학원 학위청구논문 초록신청",
    "드랍": "수강신청교과목 취소",
    "수강신청 포기": "수강신청교과목 취소",
    "수강신청 취소": "수강신청교과목 취소",
    "복수전공 포기": "교직복수(연계)전공 포기신청",
    "교직복수전공 포기": "교직복수(연계)전공 포기신청",
    "복수전공 신청": "교직복수(연계)전공 신청",
    "교직복수전공 신청": "교직복수(연계)전공 신청",
    "조기졸업": "조기졸업 신청",
    "조기": "조기졸업 신청",
    "다전공 포기": [
   "다전공(복수∙연계∙융합∙학생설계전공) 포기 신청",
       "다전공(복수∙연계∙융합∙학생설계전공) 포기 신청(2차)"
    ],
    "다전공 포기신청": [
   "다전공(복수∙연계∙융합∙학생설계전공) 포기 신청",
       "다전공(복수∙연계∙융합∙학생설계전공) 포기 신청(2차)"
    ],
    "다전공 신청": "다전공(복수∙연계∙융합∙학생설계전공) 신청",
    "등산": "4.19혁명 기념 동국인 등산대회",
    "등산대회": "4.19혁명 기념 동국인 등산대회",
    "중간고사": [
   "2025학년도 1학기 중간시험",
   "2025학년도 2학기 중간시험"
    ],
    "중간시험": [
   "2025학년도 1학기 중간시험",
   "2025학년도 2학기 중간시험"
    ], 
    "중간": [
   "2025학년도 1학기 중간시험",
   "2025학년도 2학기 중간시험"
    ],
    "전공신청": "전공미결정 학부생 전공신청",
    "전공미결정 전공신청": "전공미결정 학부생 전공신청",
    "학점교류": "WISE캠퍼스 정규학기 학점교류 신청",
    "학점교류 신청": "WISE캠퍼스 정규학기 학점교류 신청",
    "재입학": "재입학 신청",
    "계절학기": [
   "여름 계절학기 수강신청",
   "여름 계절학기",
   "겨울 계절학기 수강신청",
   "겨울 계절학기"
    ],
    "계절학기 신청": [
   "여름 계절학기 수강신청",
   "여름 계절학기",
   "겨울 계절학기 수강신청",
   "겨울 계절학기"
    ],
    "졸업논문": [
   "2025년 가을 졸업대상자 졸업논문 제출",
   "2026년 봄 졸업대상자 졸업논문 제출"
    ],
    "졸업논문 제출": [
   "2025년 가을 졸업대상자 졸업논문 제출",
   "2026년 봄 졸업대상자 졸업논문 제출"
    ],
    "가을 졸업": "2025년 가을 졸업대상자 졸업논문 제출",
    "가을 졸업논문": "2025년 가을 졸업대상자 졸업논문 제출", 
    "대체강좌": "대학원 외국어시험대체강좌 접수",
    "외국어시험 대체강좌": "대학원 외국어시험대체강좌 접수",
    "교육봉사": [
   "2025학년도 1학기 교육봉사 확인서, 응급처치및심폐소생술 타기관이수 확인서 제출",
   "2025학년도 2학기 교육봉사 확인서, 응급처치및심폐소생술 타기관이수 확인서 제출"
    ],
    "교육봉사 확인서": [
   "2025학년도 1학기 교육봉사 확인서, 응급처치및심폐소생술 타기관이수 확인서 제출",
   "2025학년도 2학기 교육봉사 확인서, 응급처치및심폐소생술 타기관이수 확인서 제출"
    ],
    "이수 확인서 제출": [
   "2025학년도 1학기 교육봉사 확인서, 응급처치및심폐소생술 타기관이수 확인서 제출",
   "2025학년도 2학기 교육봉사 확인서, 응급처치및심폐소생술 타기관이수 확인서 제출"
    ],
    "전과 신청": "전과(전공변경) 신청",
    "전과": "전과(전공변경) 신청",
    "졸업연기": "졸업연기 신청",
    "마이크로디그리": "나노∙마이크로디그리 신청",
    "마이크로": "나노∙마이크로디그리 신청",
    "성적 입력": [
   "2025학년도 1학기 성적처리(입력)",
   "2025학년도 1학기 성적처리(공시,정정)",
   "2025학년도 2학기 성적처리(입력)",
   
    ],
    "성적처리": [
   "2025학년도 1학기 성적처리(입력)",
   "2025학년도 1학기 성적처리(공시,정정)",
   "2025학년도 2학기 성적처리(입력)",
   "2025학년도 2학기 성적처리(공시,정정)"
    ],
    "성적": [
   "2025학년도 1학기 성적처리(입력)",
   "2025학년도 1학기 성적처리(공시,정정)",
   "2025학년도 2학기 성적처리(입력)",
   "2025학년도 2학기 성적처리(공시,정정)"
    ],
    "장학신청": [
   "2025학년도 2학기 교내장학신청(복지,새터민,국가유공자,종단추천)",
   "2026학년도 1학기 교내장학신청(복지,새터민,국가유공자,종단추천)"
    ],
    "장학금": [
   "2025학년도 2학기 교내장학신청(복지,새터민,국가유공자,종단추천)",
   "2026학년도 1학기 교내장학신청(복지,새터민,국가유공자,종단추천)"
    ],
    "장학": [
   "2025학년도 2학기 교내장학신청(복지,새터민,국가유공자,종단추천)",
   "2026학년도 1학기 교내장학신청(복지,새터민,국가유공자,종단추천)"
    ],
    "기말고사": [
   "2025학년도 1학기 기말시험",
   "2025학년도 2학기 기말시험"
    ],
    "기말시험": [
   "2025학년도 1학기 기말시험",
   "2025학년도 2학기 기말시험"
    ],
    "기말": [
   "2025학년도 1학기 기말시험",
   "2025학년도 2학기 기말시험"
    ],
    "보강": [
   "2025학년도 1학기 보강 시행기간",
   "2025학년도 2학기 보강 시행기간"
    ],
    "학석사 연계": [
   "2025학년도 2학기 학·석사연계과정 신청",
   "2026학년도 1학기 학·석사연계과정 신청"
    ],
    "학석사 연계과정": [
   "2025학년도 2학기 학·석사연계과정 신청",
   "2026학년도 1학기 학·석사연계과정 신청"
    ],
    "복학": [
   "2025학년도 2학기 복학 신청(1차)",
   "2025학년도 2학기 복학 신청(2차)",
   "2026학년도 1학기 복학 신청(1차)",
   "2026학년도 1학기 복학 신청(2차)"
    ], 
    "복학 신청": [
   "2025학년도 2학기 복학 신청(1차)",
   "2025학년도 2학기 복학 신청(2차)",
   "2026학년도 1학기 복학 신청(1차)",
   "2026학년도 1학기 복학 신청(2차)"
    ], 
    "최종 논문": "최종제본논문 제출마감일",
    "제본 논문": "최종제본논문 제출마감일",
    "최종제본논문": "최종제본논문 제출마감일",
    "영어성적 제출": [
   "2025년 가을 졸업대상자 영어성적 제출 마감",
   "2026년 봄 졸업대상자 영어성적 제출 마감"
    ],
    "영어 성적": [
   "2025년 가을 졸업대상자 영어성적 제출 마감",
   "2026년 봄 졸업대상자 영어성적 제출 마감"
    ],
    "수강신청": [
   "2025학년도 2학기 학부 수강 신청",
   "2026학년도 1학기 학부 수강 신청",
   "여름 계절학기 수강신청",
   "겨울 계절학기 수강신청"
    ],
    "대학원 수강신청": [
   "2025학년도 2학기 대학원 수강신청",
   "일반대학원 신입생 수강신청",
   "2026학년도 1학기 대학원 수강 신청"
    ],
    "시험 접수": "종합시험 접수",
    "제2외국어시험": "제2외국어시험 접수",
    "교원자격": "교원자격 무시험검정원서 신청",
    "무시험검정원서": "교원자격 무시험검정원서 신청",
    "대학원 OT": "일반대학원 신입생 오리엔테이션",
    "대학원 오티": "일반대학원 신입생 오리엔테이션",
    "대학원 신입생 오티": "일반대학원 신입생 오리엔테이션",
    "대학원 신입생 OT": "일반대학원 신입생 오리엔테이션",
    "학위수여식": [
   "2025년 가을 학위수여식(서울캠퍼스)",
   "2025년 가을 학위수여식(WISE캠퍼스)",
   "2026년 봄 학위수여식(서울캠퍼스)",
   "2026년 봄 학위수여식(WISE캠퍼스)"
    ],
    "교원자격증": "졸업생 교원자격증 발급",
    "등록": [
   "2025학년도 2학기 등록",
   "2026학년도 1학기 등록"
    ],
    "등록금": [
   "2025학년도 2학기 등록",
   "2026학년도 1학기 등록"
    ],
    "현장실습 동의서": "2026학년도 1학기 학교현장실습 동의서 제출",
    "현장실습": [
   "2026학년도 1학기 학교현장실습 동의서 제출",
   "2026학년도 1학기 학교현장실습 협력학교 신청 접수"
    ],
    "현장실습 협력학교": "2026학년도 1학기 학교현장실습 협력학교 신청 접수",
    "입학식": "2026학년도 입학식(서울캠퍼스)",
    "입학": "2026학년도 입학식(서울캠퍼스)",

    }

class ActionCheckAcademicCalendar(Action):
    def name(self) -> Text:
        return "action_check_academic_calendar"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:

        schedule_raw = tracker.get_slot("schedule")
        if not schedule_raw:
            dispatcher.utter_message(text="어떤 일정인지 잘 모르겠어요. 예: '휴학 언제야?'")
            return []

        normalized = SCHEDULE_SYNONYMS.get(schedule_raw.strip(), schedule_raw.strip())
        results = []

        if not isinstance(normalized, list):
            normalized = [normalized]

        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            json_path = os.path.join(current_dir, "eng-district-458211-f2-615143a7e8d0.json")

            scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
            creds = ServiceAccountCredentials.from_json_keyfile_name(json_path, scope)
            client = gspread.authorize(creds)

            sheet = client.open_by_key("1yC-iw7VDoihfqVPeXjwje1nJSIMqATovsJ6qQMHlJoc").worksheet("학사일정2025")
            records = sheet.get_all_records()

            for name in normalized:
                match = next((row for row in records if row.get("일정", "").strip() == name), None)
                if match:
                    title = match.get("일정", "일정 없음")
                    date = match.get("날짜", "날짜 없음")
                    dept = match.get("주관부서", "주관부서 없음")
                    results.append(f"📌 '{title}' 일정은 다음과 같습니다:\n📅 날짜: {date}\n🏢 주관 부서: {dept}")

            if results:
                dispatcher.utter_message(text="\n\n".join(results))
            else:
                dispatcher.utter_message(text=f"'{schedule_raw}' 관련 일정 정보를 찾을 수 없습니다.")

        except Exception as e:
            dispatcher.utter_message(text="일정 정보를 불러오는 중 오류가 발생했습니다.")
            dispatcher.utter_message(text=f"(에러 내용: {str(e)})")

        return []

class ActionResetEntranceYear(Action):
    def name(self) -> str:
        return "action_reset_entrance_year"

    def run(self, dispatcher, tracker, domain):
        return [SlotSet("entrance_year", None)]
class ActionResetGraduationSlots(Action):
    def name(self) -> str:
        return "action_reset_graduation_slots"

    def run(self, dispatcher, tracker, domain):
        return [
            SlotSet("entrance_year", None),
            SlotSet("department", None),
        ]
class ActionResetProfessorIfSubjectChanged(Action):
    def name(self) -> str:
        return "action_reset_professor_if_subject_changed"

    def run(self, dispatcher, tracker, domain):
        subject = tracker.get_slot("subject")
        last_subject = tracker.get_slot("last_subject")

        events = []
        if last_subject and subject and last_subject != subject:
            events.append(SlotSet("professor_name", None))
        
        events.append(SlotSet("last_subject", subject))
        return events

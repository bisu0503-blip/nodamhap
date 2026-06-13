# 담합 의심 실시간 대시보드

FAO 국제 식품가격지수와 국내 소비자물가지수를 비교해 담합 의심 점수를 보여주는 Streamlit 웹앱입니다.

이 앱은 법적 의미의 담합 판정 도구가 아니라, 조사 우선순위를 정하기 위한 위험 신호 대시보드입니다.

## 로컬 실행

```powershell
cd "C:\Users\yis05\Documents\Codex\2026-06-10\new-chat\outputs\collusion_dashboard"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

접속:

```text
http://localhost:8501
```

## 데이터 출처

기본 배포 버전은 앱 내부의 `data/` 폴더를 사용합니다.

- `data/FAO_Data.csv`
- `data/korea_data_flour.csv`
- `data/korea_data_sugar.csv`

사이드바에서 CSV, Excel, HTML 표 URL을 입력하면 해당 웹 데이터를 읽을 수 있습니다. KOSIS OpenAPI 키와 파라미터를 넣으면 국내 CPI를 KOSIS에서 가져올 수도 있습니다.

## 공개 웹 배포 방법: Streamlit Community Cloud

1. 이 폴더의 파일들을 GitHub 저장소에 올립니다.
2. [Streamlit Community Cloud](https://share.streamlit.io/)에 로그인합니다.
3. `New app`을 선택합니다.
4. GitHub 저장소, 브랜치, 메인 파일 `app.py`를 선택합니다.
5. Deploy를 누릅니다.

배포가 끝나면 다음과 같은 공개 주소가 생깁니다.

```text
https://your-app-name.streamlit.app
```

## 공개 웹 배포 방법: Render

이 프로젝트에는 Render용 `render.yaml`, `Procfile`, `runtime.txt`가 포함되어 있습니다.

1. 이 폴더를 GitHub 저장소에 올립니다.
2. [Render](https://render.com/)에서 `New Web Service`를 만듭니다.
3. GitHub 저장소를 연결합니다.
4. 설정은 자동 감지되거나 아래처럼 입력합니다.

```text
Build Command: pip install -r requirements.txt
Start Command: streamlit run app.py --server.port $PORT --server.address 0.0.0.0
```

배포가 끝나면 다음과 같은 공개 주소가 생깁니다.

```text
https://collusion-dashboard.onrender.com
```

## 점수 계산

최근 rolling 기간에 대해 다음 신호를 합산합니다.

- 국제 원재료 지수와 국내 CPI의 상관계수 약화
- 정규화된 가격 괴리 확대
- Isolation Forest 기반 이상치 비율

결과는 0~100점입니다.

- 0~39: 정상 범위
- 40~69: 주의
- 70~100: 강한 의심

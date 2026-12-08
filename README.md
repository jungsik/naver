# Npay Point Hunter

네이버페이 포인트 적립 기회를 검색하고 Telegram으로 알리는 개인용 탐색기입니다.

## 현재 구현 범위
- Google 뉴스 RSS 검색
- 선택적 네이버 뉴스 검색 API 연동
- 출석체크 / 이벤트 / 쇼핑 키워드 분류
- SQLite 기반 중복 알림 방지
- Telegram 신규 링크 알림
- GitHub Pages 웹 대시보드(검색·카테고리 필터·원문 바로가기)
- 최근 90일 수집 항목 최대 500건 표시
- 최근 30일 탐색 건수 요약
- 수동 적립 포인트 합계 표시용 데이터 테이블(현재 입력 명령은 미구현)

## 중요한 제한
이 프로젝트는 공개 검색 결과를 모아 웹 대시보드와 Telegram으로 보여주는 탐색 도구입니다. 네이버 계정에 로그인해 출석체크, 응모, 구매, 결제, 포인트 수령을 자동 수행하지 않습니다. 검색 결과가 실제 적립을 보장하지 않으므로 원문에서 기간, 대상, 최소 결제금액, 중복 가능 여부를 확인하세요. 네이버 공식 소비자 포인트 계정 API가 있다고 가정하지 않습니다.

## GitHub 설정
1. GitHub 저장소 루트에 이 프로젝트 파일이 올라가야 합니다.
2. Settings → Secrets and variables → Actions → New repository secret에서 아래 값을 등록합니다.
   - `TELEGRAM_BOT_TOKEN`: BotFather에서 발급한 봇 토큰
   - `TELEGRAM_CHAT_ID`: 알림을 받을 개인/그룹 chat ID
   - `NAVER_CLIENT_ID`: 선택 사항
   - `NAVER_CLIENT_SECRET`: 선택 사항
3. Actions 탭에서 `Npay Point Hunter`를 선택하고 `Run workflow`로 테스트합니다.
4. 매일 한국시간 오전 8시에 자동 실행됩니다. GitHub 스케줄은 혼잡 시 지연될 수 있습니다.
5. 첫 실행 후 Actions 배포가 성공하면 저장소 Settings → Pages에서 배포 상태를 확인하세요. 대시보드 주소는 보통 `https://jungsik.github.io/naver/` 형식입니다. 실제 공개 여부는 Pages 배포 성공 후 확인해야 합니다.
6. Actions 탭에서 `Npay Point Hunter` → `Run workflow`를 눌러 최초 실행/배포를 시작할 수 있습니다.

## 데이터 저장 안내
중복 알림 기록은 GitHub Actions 캐시로 보존합니다. 캐시는 만료·정리될 수 있으므로 영구 데이터베이스가 아니며, 캐시가 사라지면 이전에 알린 항목이 다시 알림될 수 있습니다.

## 네이버 뉴스 검색 API (선택)
네이버 개발자센터에서 검색 API 이용 신청 후 Client ID/Secret을 Actions Secrets에 등록하면 뉴스 검색 결과도 함께 수집합니다. 검색 API는 포인트 적립 API가 아닙니다.

## 보안
토큰을 코드에 직접 입력하거나 공개 저장소에 올리지 마세요. 노출되면 BotFather에서 토큰을 재발급하세요.

## 웹 대시보드
- `site/index.html`: 대시보드 화면
- `site/data.json`: 실행할 때마다 생성되는 수집 데이터
- GitHub Actions가 수집 후 GitHub Pages로 배포합니다.
- 수집 항목은 최근 90일 기준 최대 500건이며, 검색어와 분류 규칙에 따라 결과가 달라집니다.

## 다음 개선 후보
- 네이버페이 및 제휴사의 공식 이벤트 페이지 소스 추가
- 적립 조건 필드(기간/대상/최소 구매액/예상 포인트) 구조화
- 포인트 적립 내역 CSV 업로드 또는 수동 입력 기능
- 구매 전 포인트·할인·배송비를 반영한 실질 혜택 계산

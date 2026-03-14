## AI Macro Manager (PyQt5)

간단한 데스크톱 매크로 매니저 예제입니다.

### 주요 기능
- 액션별 **옵션 자동 설정**(프리셋) 지원
- 단계 추가/실행
- 시나리오 JSON 저장/불러오기
- 실제 매크로 실행(이미지 찾기, 클릭, 키보드 입력, 대기)
- 브라우저 창 활성화 후 키워드로 탭/주소 이동(`브라우저 탭 찾기`)

### 실행
```bash
pip install PyQt5 pyautogui pygetwindow opencv-python
python macro_manager.py
```

> 참고: 화면 자동화는 실제 데스크톱 화면에 영향을 줍니다. 테스트는 가상환경/보조 모니터에서 권장합니다.

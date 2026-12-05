<script setup lang="ts">
// @trace FR-AUTH-13 FR-AUTH-04
// Shown instead of the screen when GET /auth/me succeeded with no (active) farm membership (ADR-0162). Login success is not access
// to a farm (FR-AUTH-13): affiliation comes from an invitation (SCR-ACCOUNT-04) or from opening a farm account (ADR-0092 #8).
// Wording confirmed in WO-111 (the screen spec only names the screen, A-16, and gives no text); invitations expire after
// 6 days (ADR-0072). No links: while this notice replaces every screen, no other screen can be shown here (shared-file note in RESULT).
</script>

<template>
  <section class="no-membership" aria-labelledby="no-membership-title">
    <h1 id="no-membership-title">소속된 농가가 없습니다</h1>
    <p>이 계정은 아직 어느 농가에도 소속되어 있지 않아 사용할 수 있는 화면이 없습니다.</p>
    <p>농가 대표자에게 초대를 받았다면, 받은 초대 링크를 열어 초대를 수락해 주세요. 초대는 발송 후 6일 동안 유효합니다.</p>
    <p>초대를 받지 못했다면 농가 대표자(농장주)에게 초대를 요청해 주세요. 직접 농가를 개설해야 한다면 시스템 관리자에게 문의해 주세요.</p>
  </section>
</template>

<style scoped>
.no-membership {
  display: grid;
  gap: var(--space-3);
  max-width: 560px;
  margin: var(--space-8) auto;
}
</style>

<script setup lang="ts">
// @trace FR-AUTH-23 FR-AUTH-07
// First account registration outside the shell (FR-AUTH-23): a user who belongs to no account only gets the 'no affiliation' notice
// inside the shell, so the form has its own page. After success the permissions are read again (the creator now holds FARM_OWNER,
// created by the server rule, never by this request) and the account screen opens with the confirmation.
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAccessStore } from '@/shell/access'
import { createFarm } from '../api'
import CreateForm from '../components/CreateForm.vue'
import { flash } from '../flash'
import { PASSWORD_CHANGE_PATH, describeError } from '../rules'
import '../farmBusiness.css'

const access = useAccessStore()
const router = useRouter()
const busy = ref(false)
const banner = ref('')
const fieldErrors = ref<Record<string, string>>({})

async function create(body: { business_name: string; business_type: string }) {
  busy.value = true
  banner.value = ''
  fieldErrors.value = {}
  try {
    const created = await createFarm(body)
    await access.reload()
    access.setActiveFarm(created.farm_business_id)
    flash.value = '영농경영계정을 등록했습니다. FARM_OWNER(농장주) 역할이 자동으로 부여되었습니다. 다음 단계로 자격 검증을 제출해 주세요.'
    await router.push('/account/farm-businesses')
  } catch (e) {
    const v = describeError(e, ['business_name', 'business_type'])
    if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
    fieldErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="fb-create-page" aria-labelledby="fb-create-title">
    <h1 id="fb-create-title">신규 영농경영계정 등록</h1>
    <p class="fb-lead">영농경영계정은 농장·경영체 단위의 계정입니다. 등록하면 대표자가 되고 FARM_OWNER(농장주) 역할이 자동으로 부여됩니다.</p>
    <CreateForm id-prefix="fb-first" :busy="busy" :banner="banner" :field-errors="fieldErrors" @submit="create" />
  </main>
</template>

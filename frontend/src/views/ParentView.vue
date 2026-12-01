<template>
  <div>
    <!-- SETUP -->
    <div v-if="mode === 'setup'" class="card login-card">
      <h2>&#x1F510; Nastav PIN rodiče</h2>
      <p class="muted">První spuštění – zvol PIN pro rodičovský přístup.</p>
      <div class="pin-form">
        <input v-model="loginPin" type="password" inputmode="numeric" placeholder="Nový PIN"
          class="pin-input" maxlength="8" @keyup.enter="doSetup" :disabled="loginLoading" />
        <button class="btn btn-primary" @click="doSetup" :disabled="loginLoading || !loginPin">
          {{ loginLoading ? 'Ukládám…' : 'Nastavit PIN' }}
        </button>
      </div>
      <p v-if="loginError" class="error-msg">{{ loginError }}</p>
    </div>

    <!-- LOGIN -->
    <div v-else-if="mode === 'login'" class="card login-card">
      <h2>&#x1F513; Přihlášení rodiče</h2>
      <p class="muted">Zadej PIN pro přístup do rodičovského rozhraní.</p>
      <div class="pin-form">
        <input v-model="loginPin" type="password" inputmode="numeric" placeholder="PIN"
          class="pin-input" maxlength="8" @keyup.enter="doLogin" :disabled="loginLoading" />
        <button class="btn btn-primary" @click="doLogin" :disabled="loginLoading || !loginPin">
          {{ loginLoading ? 'Přihlašuji…' : 'Přihlásit' }}
        </button>
      </div>
      <p v-if="loginError" class="error-msg">{{ loginError }}</p>
    </div>

    <!-- HLAVNÍ ROZHRANÍ -->
    <template v-else-if="mode === 'app'">
      <div class="card rate-card">
        <span v-if="rate" class="rate-values">
          &#x26A1; BTC/CZK: {{ rate.rate_czk_per_btc.toLocaleString('cs-CZ') }}
          <span class="rate-sep">&middot;</span>
          BTC/USD: {{ rate.rate_usd_per_btc.toLocaleString('en-US') }}
        </span>
        <span v-else class="muted">Načítám kurz…</span>
        <button class="btn btn-ghost btn-sm logout-btn" @click="logout">&#x1F6AA; Odhlásit</button>
      </div>

      <!-- SPRÁVA DĚTÍ -->
      <div class="card">
        <div class="section-header">
          <h2>&#x1F466; Správa dětí</h2>
          <button class="btn btn-primary btn-sm" @click="openChildForm(null)">+ Přidat dítě</button>
        </div>
        <div v-if="children.length === 0" class="empty">Zatím žádné děti. Přidej první dítě.</div>
        <div v-else class="table-scroll">
          <table class="table">
            <thead><tr><th>Jméno</th><th>Lightning adresa</th><th>Metoda</th><th>PIN</th><th>Stav</th><th></th></tr></thead>
            <tbody>
              <tr v-for="child in children" :key="child.id" :class="{ inactive: !child.active }">
                <td><strong>{{ child.name }}</strong></td>
                <td>
                  <span v-if="child.ln_address && child.ln_address !== 'string'" class="ln-addr">&#x26A1; {{ child.ln_address }}</span>
                  <span v-else class="muted">nenastavena</span>
                </td>
                <td>
                  <span class="method-badge" :class="child.payout_method">
                    {{ child.payout_method === 'ln_address' ? '&#x26A1; Přímá platba' : '&#x1F4F1; Voucher QR' }}
                  </span>
                </td>
                <td>
                  <span v-if="child.has_pin" class="badge badge-paid">&#x1F512; Nastaven</span>
                  <span v-else class="muted">bez PINu</span>
                </td>
                <td><span :class="child.active ? 'badge badge-paid' : 'badge badge-failed'">{{ child.active ? 'Aktivní' : 'Neaktivní' }}</span></td>
                <td class="actions">
                  <button class="btn btn-ghost btn-sm" @click="openChildForm(child)">&#x270F;&#xFE0F; Upravit</button>
                  <button class="btn btn-ghost btn-sm" @click="openChildPin(child)">&#x1F511; PIN</button>
                  <button class="btn btn-ghost btn-sm" @click="openStreakConfig(child)">&#x1F525; Streak</button>
                  <button v-if="child.active"  class="btn btn-warning btn-sm" @click="deactivate(child)" title="Deaktivovat">&#x23F8;</button>
                  <button v-if="!child.active" class="btn btn-success  btn-sm" @click="activate(child)"   title="Aktivovat">&#x25B6;&#xFE0F;</button>
                  <button class="btn btn-danger btn-sm" @click="confirmDelete(child)" title="Trvale vymazat">&#x1F5D1;&#xFE0F;</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Formulář dítěte -->
      <div v-if="childForm.show" class="overlay" @click.self="childForm.show = false">
        <div class="modal">
          <h3>{{ childForm.id ? 'Upravit dítě' : 'Přidat dítě' }}</h3>
          <label class="form-label">Jméno</label>
          <input v-model="childForm.name" class="form-input" placeholder="např. Lukáš" />
          <label class="form-label">Metoda výplaty</label>
          <div class="radio-group">
            <label class="radio-option" :class="{ active: childForm.payout_method === 'ln_address' }">
              <input type="radio" v-model="childForm.payout_method" value="ln_address" />
              &#x26A1; Přímá platba na Lightning adresu
            </label>
            <label class="radio-option" :class="{ active: childForm.payout_method === 'voucher' }">
              <input type="radio" v-model="childForm.payout_method" value="voucher" />
              &#x1F4F1; LNURL-withdraw voucher (QR kód)
            </label>
          </div>
          <div v-if="childForm.payout_method === 'ln_address'">
            <label class="form-label">&#x26A1; Lightning adresa</label>
            <input v-model="childForm.ln_address" class="form-input"
              placeholder="např. jmeno@bitlifi.com nebo +420XXXXXXXXX@bitlifi.com"
              :class="{ 'input-error': childForm.ln_address && !isValidLnAddress(childForm.ln_address) }" />
            <p v-if="childForm.ln_address && !isValidLnAddress(childForm.ln_address)" class="field-hint error">
              Musí mít formát <code>něco@doména.tld</code>
            </p>
            <p v-else class="field-hint">BitLifi: <code>+420XXXXXXXXX@bitlifi.com</code></p>
          </div>
          <div v-else>
            <p class="field-hint">&#x1F4F1; QR kód se zobrazí rodiči po výplatě.</p>
          </div>
          <p v-if="childForm.error" class="error-msg">{{ childForm.error }}</p>
          <div class="modal-actions">
            <button class="btn btn-ghost" @click="childForm.show = false">Zrušit</button>
            <button class="btn btn-primary" @click="saveChild"
              :disabled="!childForm.name || (childForm.payout_method === 'ln_address' && !isValidLnAddress(childForm.ln_address)) || childForm.saving">
              {{ childForm.saving ? 'Ukládám…' : (childForm.id ? 'Uložit změny' : 'Přidat') }}
            </button>
          </div>
        </div>
      </div>

      <!-- PIN dítěte -->
      <div v-if="childPinForm.show" class="overlay" @click.self="childPinForm.show = false">
        <div class="modal">
          <h3>&#x1F511; PIN – {{ childPinForm.child?.name }}</h3>
          <p class="field-hint">
            {{ childPinForm.child?.has_pin
              ? 'PIN je nastaven. Zadáním nového PINu ho změníš.'
              : 'Dítě zatím PIN nemá, přihlašuje se jen výběrem jména.' }}
          </p>
          <label class="form-label">Nový PIN (4–6 číslic)</label>
          <input
            v-model="childPinForm.pin"
            class="form-input child-pin-input"
            type="password"
            inputmode="numeric"
            autocomplete="off"
            maxlength="6"
            placeholder="••••"
            :disabled="childPinForm.saving"
            @input="childPinForm.pin = childPinForm.pin.replace(/\D/g, '').slice(0, 6)"
            @keyup.enter="saveChildPin"
          />
          <p v-if="childPinForm.error" class="error-msg">{{ childPinForm.error }}</p>
          <div class="modal-actions">
            <button v-if="childPinForm.child?.has_pin" class="btn btn-danger"
              @click="removeChildPin" :disabled="childPinForm.saving">Odebrat PIN</button>
            <button class="btn btn-ghost" @click="childPinForm.show = false" :disabled="childPinForm.saving">Zrušit</button>
            <button class="btn btn-primary" @click="saveChildPin"
              :disabled="childPinForm.saving || !/^\d{4,6}$/.test(childPinForm.pin)">
              {{ childPinForm.saving ? 'Ukládám…' : 'Uložit PIN' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Potvrzení smazání -->
      <div v-if="deleteModal.show" class="overlay" @click.self="deleteModal.show = false">
        <div class="modal modal-danger">
          <h3>&#x1F5D1;&#xFE0F; Trvale vymazat dítě?</h3>
          <p>Chystáš se trvale smazat <strong>{{ deleteModal.child?.name }}</strong> a všechna jeho data.</p>
          <p class="warning-text">&#x26A0;&#xFE0F; Tato akce je nevratná!</p>
          <p v-if="deleteModal.error" class="error-msg">{{ deleteModal.error }}</p>
          <div class="modal-actions">
            <button class="btn btn-ghost" @click="deleteModal.show = false">Zrušit</button>
            <button class="btn btn-danger" @click="doDelete" :disabled="deleteModal.deleting">
              {{ deleteModal.deleting ? 'Mažu…' : 'Ano, smazat' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Streak konfigurace -->
      <div v-if="streakCfg.show" class="overlay" @click.self="streakCfg.show = false">
        <div class="modal modal-wide">
          <h3>&#x1F525; Streak bonusy – {{ streakCfg.childName }}</h3>
          <div v-if="streakCfg.loading" class="muted">Načítám…</div>
          <template v-else>
            <!-- Záložky -->
            <div class="streak-tabs">
              <button v-for="tab in streakTabs" :key="tab.id"
                class="streak-tab" :class="{ active: streakCfg.activeTab === tab.id }"
                @click="streakCfg.activeTab = tab.id">{{ tab.label }}</button>
            </div>

            <!-- Milníky -->
            <template v-if="streakCfg.activeTab === 'milestones'">
              <p class="section-hint">Počet dní &rarr; základní odměna v satoshi</p>
              <div class="streak-rows">
                <div v-for="(m, i) in streakCfg.milestones" :key="i" class="streak-row-edit">
                  <input v-model.number="m.days" type="number" min="1" class="form-input streak-inp" placeholder="dny" />
                  <span class="streak-arrow">&rarr;</span>
                  <input v-model.number="m.base_sats" type="number" min="1" class="form-input streak-inp" placeholder="sats" />
                  <button class="btn btn-danger btn-sm" @click="streakCfg.milestones.splice(i,1)">&times;</button>
                </div>
              </div>
              <button class="btn btn-ghost btn-sm" @click="streakCfg.milestones.push({ days: 0, base_sats: 0 })">+ Přidat milník</button>
            </template>

            <!-- Multiplikátory -->
            <template v-if="streakCfg.activeTab === 'multipliers'">
              <p class="section-hint">Průměrný počet úkolů/den &rarr; násobitel odměny</p>
              <div class="streak-rows">
                <div v-for="(m, i) in streakCfg.multipliers" :key="i" class="streak-row-edit">
                  <input v-model.number="m.min_avg" type="number" min="0" step="0.5" class="form-input streak-inp" placeholder="min avg" />
                  <span class="streak-arrow">&rarr;</span>
                  <input v-model.number="m.factor" type="number" min="1" step="0.1" class="form-input streak-inp" placeholder="faktor" />
                  <button class="btn btn-danger btn-sm" @click="streakCfg.multipliers.splice(i,1)">&times;</button>
                </div>
              </div>
              <button class="btn btn-ghost btn-sm" @click="streakCfg.multipliers.push({ min_avg: 0, factor: 1 })">+ Přidat multiplikátor</button>
            </template>

            <!-- Úrovně / Ranks -->
            <template v-if="streakCfg.activeTab === 'ranks'">
              <p class="section-hint">Název a ikona úrovně dle minimálního počtu dní streaku</p>
              <div class="streak-rows">
                <div v-for="(r, i) in streakCfg.ranks" :key="i" class="streak-row-edit">
                  <input v-model.number="r.min_days" type="number" min="1" class="form-input streak-inp" placeholder="dny" title="Min. dní" />
                  <span class="streak-arrow">dní</span>
                  <!-- Emoji picker -->
                  <div class="emoji-wrap">
                    <button type="button" class="emoji-btn" :title="'Vybrat ikonu'" @click.stop="streakCfg.pickerOpen = streakCfg.pickerOpen === i ? null : i">{{ r.icon || '&#x1F525;' }}</button>
                    <div v-if="streakCfg.pickerOpen === i" class="emoji-picker" @click.stop>
                      <div class="emoji-picker-header">
                        <span class="emoji-picker-title">Vyber ikonu</span>
                        <button type="button" class="emoji-picker-close" @click.stop="streakCfg.pickerOpen = null">&times;</button>
                      </div>
                      <div class="emoji-picker-grid">
                        <button v-for="e in EMOJI_LIST" :key="e" type="button" class="emoji-option"
                          @click.stop="r.icon = e; streakCfg.pickerOpen = null">{{ e }}</button>
                      </div>
                    </div>
                  </div>
                  <input v-model="r.label" type="text" class="form-input streak-inp-label" placeholder="Název úrovně" title="Název" />
                  <button class="btn btn-danger btn-sm" @click="streakCfg.ranks.splice(i,1)">&times;</button>
                </div>
              </div>
              <button class="btn btn-ghost btn-sm" @click="streakCfg.ranks.push({ min_days: 1, icon: '&#x1F525;', label: '' })">+ Přidat úroveň</button>
            </template>

            <p v-if="streakCfg.error" class="error-msg">{{ streakCfg.error }}</p>
            <div class="modal-actions">
              <button class="btn btn-ghost" @click="streakCfg.show = false">Zrušit</button>
              <button class="btn btn-primary" @click="saveStreakCfg" :disabled="streakCfg.saving">
                {{ streakCfg.saving ? 'Ukládám…' : 'Uložit' }}
              </button>
            </div>
          </template>
        </div>
      </div>

      <!-- SPRÁVA ÚKOLŮ -->
      <div class="card">
        <div class="section-header">
          <h2>&#x1F4CB; Správa úkolů</h2>
          <button class="btn btn-primary btn-sm" @click="openTaskForm(null)">+ Přidat úkol</button>
        </div>
        <div v-if="allTasks.length === 0" class="empty">Zatím žádné úkoly.</div>
        <div v-else class="table-scroll">
          <table class="table">
            <thead><tr><th>Název</th><th>Odměna</th><th>Denní limit</th><th>Týdenní limit</th><th>Sdílení</th><th>Stav</th><th></th></tr></thead>
            <tbody>
              <tr v-for="task in allTasks" :key="task.id" :class="{ inactive: !task.active }">
                <td><strong>{{ task.title }}</strong></td>
                <td>{{ task.reward_czk }} CZK</td>
                <td><span class="limit-badge">{{ task.daily_limit === 0 ? '&#x221E;' : task.daily_limit + '&times; / den' }}</span></td>
                <td>
                  <span class="limit-badge limit-badge-week" v-if="task.weekly_limit > 0">{{ task.weekly_limit }}&times; / týden</span>
                  <span class="muted" v-else>&#8211;</span>
                </td>
                <td>
                  <span v-if="task.shared" class="badge badge-shared">&#x1F465; Sdílený</span>
                  <span v-else class="muted">&#8211;</span>
                </td>
                <td><span :class="task.active ? 'badge badge-paid' : 'badge badge-failed'">{{ task.active ? 'Aktivní' : 'Neaktivní' }}</span></td>
                <td class="actions">
                  <button class="btn btn-ghost btn-xs" @click="openTaskForm(task)">&#x270F;&#xFE0F;</button>
                  <button class="btn btn-danger btn-xs" @click="removeTask(task)" title="Smazat/deaktivovat">&#x1F5D1;&#xFE0F;</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Formulář úkol -->
      <div v-if="taskForm.show" class="overlay" @click.self="taskForm.show = false">
        <div class="modal">
          <h3>{{ taskForm.id ? 'Upravit úkol' : 'Přidat úkol' }}</h3>
          <label class="form-label">Název úkolu</label>
          <input v-model="taskForm.title" class="form-input" placeholder="např. Mytí nádobí" />
          <label class="form-label">Odměna (CZK)</label>
          <input v-model.number="taskForm.reward_czk" type="number" min="0.5" step="0.5" class="form-input" placeholder="5" />
          <label class="form-label">Denní limit splnění</label>
          <div class="limit-options">
            <button v-for="opt in dailyLimitOptions" :key="opt.value"
              class="btn btn-sm" :class="taskForm.daily_limit === opt.value ? 'btn-primary' : 'btn-ghost'"
              @click="taskForm.daily_limit = opt.value">{{ opt.label }}</button>
          </div>
          <p class="field-hint">{{ taskForm.daily_limit === 0 ? 'Dítě může splnit úkol libovolněkrát za den.' : `Dítě může splnit úkol max. ${taskForm.daily_limit}&times; za den.` }}</p>
          <label class="form-label" style="margin-top: 0.75rem">Týdenní limit splnění</label>
          <div class="limit-options">
            <button v-for="opt in weeklyLimitOptions" :key="opt.value"
              class="btn btn-sm" :class="taskForm.weekly_limit === opt.value ? 'btn-primary' : 'btn-ghost'"
              @click="taskForm.weekly_limit = opt.value">{{ opt.label }}</button>
          </div>
          <p class="field-hint">{{ taskForm.weekly_limit === 0 ? 'Týdenní limit není nastaven.' : `Dítě může splnit úkol max. ${taskForm.weekly_limit}&times; za týden.` }}</p>

          <!-- Sdílený úkol toggle -->
          <div class="shared-toggle-row" style="margin-top: 0.75rem">
            <label class="shared-toggle-label">
              <span class="form-label" style="margin: 0">&#x1F465; Sdílený úkol</span>
              <button
                type="button"
                class="toggle-btn"
                :class="{ 'toggle-on': taskForm.is_shared }"
                @click="taskForm.is_shared = !taskForm.is_shared"
                :aria-pressed="taskForm.is_shared"
                aria-label="Sdílený úkol"
              >
                <span class="toggle-thumb"></span>
              </button>
            </label>
            <p class="field-hint">
              {{ taskForm.is_shared
                ? 'Sdílený úkol může splnit každé dítě zvlášť (každé má vlastní limit).'
                : 'Běžný úkol má společný limit: když ho splní jedno dítě, druhé už ne.' }}
            </p>
          </div>

          <div v-if="taskForm.id" style="margin-top: 0.5rem">
            <label class="form-label">Stav</label>
            <div class="radio-group">
              <label class="radio-option" :class="{ active: taskForm.active }">
                <input type="radio" v-model="taskForm.active" :value="true" /> Aktivní
              </label>
              <label class="radio-option" :class="{ active: !taskForm.active }">
                <input type="radio" v-model="taskForm.active" :value="false" /> Neaktivní
              </label>
            </div>
          </div>
          <p v-if="taskForm.error" class="error-msg">{{ taskForm.error }}</p>
          <div class="modal-actions">
            <button class="btn btn-ghost" @click="taskForm.show = false">Zrušit</button>
            <button class="btn btn-primary" @click="saveTask"
              :disabled="!taskForm.title || !taskForm.reward_czk || taskForm.saving">
              {{ taskForm.saving ? 'Ukládám…' : (taskForm.id ? 'Uložit změny' : 'Přidat úkol') }}
            </button>
          </div>
        </div>
      </div>

      <!-- Čeká na schválení -->
      <div class="card">
        <h2>&#x231B; Čeká na schválení ({{ pending.length }})</h2>
        <div v-if="pending.length === 0" class="empty">Vše schváleno &#x2713;</div>
        <div v-else class="table-scroll table-scroll-sm">
          <table class="table">
            <thead><tr><th>Dítě</th><th>Úkol</th><th>Odměna</th><th>Splněno</th><th>Akce</th></tr></thead>
            <tbody>
              <tr v-for="c in pending" :key="c.id">
                <td>{{ c.child_name || childName(c.child_id) }}</td>
                <td>{{ c.task_title }}</td>
                <td>{{ c.reward_czk }} CZK</td>
                <td class="submitted-date">{{ fmtDateTime(c.submitted_at) }}</td>
                <td class="actions">
                  <button class="btn btn-success" @click="approve(c)">&#x2713; Schválit</button>
                  <button class="btn btn-danger"  @click="reject(c)">&times; Zamítnout</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Výplata -->
      <div class="card">
        <h2>&#x1F4B8; Výplata odměn</h2>
        <div v-if="activeChildren.length === 0" class="empty">Nejdřív přidej aktivní dítě.</div>
        <div v-for="child in activeChildren" :key="child.id" class="child-payout-row">
          <div class="child-info">
            <strong>{{ child.name }}</strong>

            <!-- Nový rozpad balance -->
            <template v-if="balances[child.id]">
              <div class="payout-breakdown">
                <!-- Base -->
                <span class="pb-item">
                  <span class="pb-label">Schváleno</span>
                  <span class="pb-val">{{ balances[child.id].approved_base_sats ?? balances[child.id].total_sats }} sats</span>
                </span>
                <!-- Multiplikátor — jen pokud > 0 -->
                <template v-if="(balances[child.id].estimated_multiplier_bonus_sats ?? 0) > 0">
                  <span class="pb-sep">+</span>
                  <span class="pb-item">
                    <span class="pb-label">Multiplikátor ✨</span>
                    <span class="pb-val pb-val--bonus">{{ balances[child.id].estimated_multiplier_bonus_sats }} sats</span>
                  </span>
                </template>
                <!-- Streak bonusy — jen pokud > 0 -->
                <template v-if="(balances[child.id].approved_bonus_sats ?? 0) > 0">
                  <span class="pb-sep">+</span>
                  <span class="pb-item">
                    <span class="pb-label">Bonusy 🔥</span>
                    <span class="pb-val pb-val--bonus">{{ balances[child.id].approved_bonus_sats }} sats</span>
                  </span>
                </template>
                <!-- Celkem -->
                <span class="pb-sep">=</span>
                <span class="pb-item pb-item--total">
                  <span class="pb-label">Celkem</span>
                  <span class="pb-val pb-val--total">{{ balances[child.id].total_sats }} sats &middot; {{ balances[child.id].total_czk }} CZK</span>
                </span>
              </div>
            </template>
            <span class="muted" v-else>Načítám…</span>

            <span v-if="child.payout_method === 'ln_address' && child.ln_address && child.ln_address !== 'string'" class="addr">&#x26A1; {{ child.ln_address }}</span>
            <span v-else class="addr voucher-label">&#x1F4F1; Voucher (QR kód)</span>
          </div>
          <button class="btn btn-primary"
            :disabled="!balances[child.id] || balances[child.id].pending_count === 0 || paying[child.id]"
            @click="startPay(child)">
            {{ paying[child.id] ? 'Odesílám…' : 'Vyplatit' }}
          </button>
        </div>
      </div>

      <!-- Historie výplat -->
      <div class="card" v-if="activeChildren.length > 0">
        <h2>&#x1F4DC; Historie výplat</h2>
        <div class="child-tabs" v-if="activeChildren.length > 1">
          <button v-for="child in activeChildren" :key="child.id"
            class="btn" :class="selectedChild?.id === child.id ? 'btn-primary' : 'btn-ghost'"
            @click="loadPayoutHistory(child)">{{ child.name }}</button>
        </div>
        <div v-if="payoutHistory.length === 0" class="empty">Zatím žádné výplaty.</div>
        <div v-else class="table-scroll">
          <table class="table">
            <thead><tr><th>Datum</th><th>Sats</th><th>CZK</th><th>Metoda</th><th>Stav</th><th></th></tr></thead>
            <tbody>
              <tr v-for="p in payoutHistory" :key="p.id">
                <td>{{ fmt(p.paid_at || p.created_at) }}</td>
                <td>{{ p.total_sats }}</td>
                <td>{{ p.total_czk }}</td>
                <td><span class="method-badge" :class="p.payout_method">{{ p.payout_method === 'ln_address' ? '&#x26A1; LN' : '&#x1F4F1; QR' }}</span></td>
                <td><span :class="'badge badge-' + p.status">{{ statusLabel(p.status) }}</span></td>
                <td class="actions">
                  <button v-if="p.payout_method === 'ln_address'" class="btn btn-ghost btn-sm" @click="checkStatus(p)" :disabled="checking[p.id]">&#x21BB;</button>
                  <button v-if="p.payout_method === 'voucher'" class="btn btn-ghost btn-sm" @click="showVoucherQr(p)" :disabled="loadingQr[p.id]">{{ loadingQr[p.id] ? '…' : 'QR' }}</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <PinModal v-if="modal.show" :title="modal.title" :message="modal.message"
        ref="pinModalRef" @confirm="onPinConfirm" @cancel="modal.show = false" />

      <!-- QR modal -->
      <div v-if="qrModal.show" class="overlay" @click.self="qrModal.show = false">
        <div class="qr-modal">
          <h3>&#x1F4F1; Voucher QR kód</h3>
          <p class="qr-hint">Dítě naskenuje QR kód svým Lightning peněženkou.</p>
          <img :src="'data:image/png;base64,' + qrModal.qr" alt="LNURL-withdraw QR" class="qr-img" width="260" height="260" />
          <p class="lnurl-str">{{ qrModal.lnurl }}</p>
          <button class="btn btn-primary" @click="qrModal.show = false">Zavřít</button>
        </div>
      </div>
    </template>

    <div v-if="toast.show" class="toast" :class="'toast-' + toast.type">{{ toast.msg }}</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, reactive } from 'vue'
import PinModal from '../components/PinModal.vue'
import {
  getPending, approveCompletion, rejectCompletion,
  getChildren, getBalance, payChild,
  getPayoutHistory, getPayoutStatus, getVoucherQr,
  getRate, parentLogin, setupPin,
  createChild, updateChild, deactivateChild, activateChild, deleteChild,
  setChildPin, clearChildPin,
  getAllTasks, createTask, updateTask, deleteTask,
  getStreakConfig, saveStreakConfig,
  getRankLabels, saveRankLabels
} from '../api.js'

const emit = defineEmits(['children-changed'])

const EMOJI_LIST = [
  '\u{1F525}','\u{1F525}\u{1F525}','\u{1F525}\u{1F525}\u{1F525}','\u26A1','\u2604\uFE0F','\u{1F30B}','\u{1F3C6}','\u{1F48E}','\u{1F94B}','\u{1F3AF}',
  '\u{1F680}','\u{1F4AA}','\u{1F981}','\u{1F409}','\u{1F451}','\u{1F31F}','\u2B50','\u{1F396}\uFE0F','\u{1F3C5}','\u{1F929}',
  '\u{1F4AF}','\u{1F511}','\u{1F5E1}\uFE0F','\u{1F6E1}\uFE0F','\u2694\uFE0F','\u{1F9E0}','\u{1F44A}','\u{1F947}','\u{1F948}','\u{1F949}',
]

const mode         = ref('login')
const loginPin     = ref('')
const loginError   = ref('')
const loginLoading = ref(false)

const IDLE_MS = 60_000
let idleTimer = null

function resetIdleTimer() {
  clearTimeout(idleTimer)
  idleTimer = setTimeout(() => {
    if (mode.value === 'app') { logout(); showToast('Automaticky odhlášen z důvodu nečinnosti', 'warn') }
  }, IDLE_MS)
}
function startIdleWatch() {
  ['mousemove','mousedown','keydown','touchstart','scroll','click']
    .forEach(e => window.addEventListener(e, resetIdleTimer, { passive: true }))
  resetIdleTimer()
}
function stopIdleWatch() {
  clearTimeout(idleTimer)
  ;['mousemove','mousedown','keydown','touchstart','scroll','click']
    .forEach(e => window.removeEventListener(e, resetIdleTimer))
}
onUnmounted(() => stopIdleWatch())

onMounted(async () => {
  try {
    const r = await fetch('/api/auth/verify', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pin: '' })
    })
    const data = await r.json()
    if (data.detail?.includes('není nastaven')) mode.value = 'setup'
  } catch {}
})

async function doSetup() {
  if (!loginPin.value) return
  loginLoading.value = true; loginError.value = ''
  try { await setupPin(loginPin.value); showToast('PIN nastaven!', 'ok'); mode.value = 'login'; loginPin.value = '' }
  catch (e) { loginError.value = e.message }
  finally { loginLoading.value = false }
}
async function doLogin() {
  if (!loginPin.value) return
  loginLoading.value = true; loginError.value = ''
  try {
    await parentLogin(loginPin.value)
    mode.value = 'app'; loginPin.value = ''
    startIdleWatch()
    await loadAll()
    if (activeChildren.value.length > 0) await loadPayoutHistory(activeChildren.value[0])
  } catch (e) {
    if (e.message?.includes('není nastaven')) mode.value = 'setup'
    else loginError.value = e.message || 'Chybný PIN'
  } finally { loginLoading.value = false }
}
function logout() {
  stopIdleWatch()
  window.__parentToken = null; mode.value = 'login'
  childPinForm.show = false; childPinForm.pin = ''
  pending.value = []; children.value = []; payoutHistory.value = []; allTasks.value = []
  Object.keys(balances).forEach(k => delete balances[k])
}

const pending       = ref([])
const children      = ref([])
const allTasks      = ref([])
const balances      = reactive({})
const paying        = reactive({})
const checking      = reactive({})
const loadingQr     = reactive({})
const rate          = ref(null)
const payoutHistory = ref([])
const selectedChild = ref(null)
const pinModalRef   = ref(null)
const modal         = ref({ show: false, title: '', message: '', action: null, target: null })
const qrModal       = ref({ show: false, qr: '', lnurl: '' })
const toast         = ref({ show: false, msg: '', type: 'ok' })
const childForm     = reactive({ show: false, id: null, name: '', payout_method: 'ln_address', ln_address: '', error: '', saving: false })
const childPinForm  = reactive({ show: false, child: null, pin: '', error: '', saving: false })
const deleteModal   = reactive({ show: false, child: null, deleting: false, error: '' })
const taskForm      = reactive({ show: false, id: null, title: '', reward_czk: 5, daily_limit: 1, weekly_limit: 0, is_shared: false, active: true, error: '', saving: false })
const streakCfg     = reactive({
  show: false, childId: null, childName: '', loading: false, saving: false,
  activeTab: 'milestones',
  milestones: [], multipliers: [], ranks: [],
  pickerOpen: null,
  error: ''
})

const streakTabs = [
  { id: 'milestones',  label: 'Milníky' },
  { id: 'multipliers', label: 'Multiplikátory' },
  { id: 'ranks',       label: 'Úrovně' },
]

const dailyLimitOptions  = [{ value:1,label:'1× za den'},{value:2,label:'2× za den'},{value:3,label:'3× za den'},{value:5,label:'5× za den'},{value:0,label:'∞ neomezeno'}]
const weeklyLimitOptions = [{value:0,label:'– žádný'},{value:1,label:'1× týdně'},{value:2,label:'2× týdně'},{value:3,label:'3× týdně'},{value:5,label:'5× týdně'},{value:7,label:'7× týdně'}]
const activeChildren = computed(() => children.value.filter(c => c.active))

async function loadAll() {
  const [p, ch, r, tasks] = await Promise.all([
    getPending().catch(() => []),
    getChildren().catch(() => []),
    getRate().catch(() => null),
    getAllTasks().catch(() => [])
  ])
  pending.value = p; children.value = ch; allTasks.value = tasks
  emit('children-changed')
  if (r) rate.value = r
  for (const child of ch.filter(c => c.active)) {
    getBalance(child.id).then(b => { balances[child.id] = b }).catch(() => {})
  }
}
async function loadPayoutHistory(child) {
  selectedChild.value = child
  payoutHistory.value = await getPayoutHistory(child.id).catch(() => [])
}

async function openStreakConfig(child) {
  streakCfg.childId = child.id; streakCfg.childName = child.name
  streakCfg.loading = true; streakCfg.error = ''
  streakCfg.activeTab = 'milestones'
  streakCfg.pickerOpen = null
  streakCfg.show = true
  try {
    const [cfg, rankData] = await Promise.all([
      getStreakConfig(child.id),
      getRankLabels(child.id).catch(() => ({ ranks: [] }))
    ])
    streakCfg.milestones  = cfg.milestones.map(m => ({ days: m.days, base_sats: m.base_sats }))
    streakCfg.multipliers = cfg.multipliers.map(m => ({ min_avg: m.min_avg, factor: m.factor }))
    streakCfg.ranks       = (rankData.ranks || []).map(r => ({ min_days: r.min_days, icon: r.icon, label: r.label }))
  } catch (e) { streakCfg.error = e.message }
  finally { streakCfg.loading = false }
}
async function saveStreakCfg() {
  streakCfg.saving = true; streakCfg.error = ''
  try {
    await saveStreakConfig(streakCfg.childId, { milestones: streakCfg.milestones, multipliers: streakCfg.multipliers })
    const sorted = [...streakCfg.ranks].sort((a, b) => b.min_days - a.min_days)
    await saveRankLabels(streakCfg.childId, { ranks: sorted })
    showToast('Streak config uložen ✓', 'ok'); streakCfg.show = false
  } catch (e) { streakCfg.error = e.message }
  finally { streakCfg.saving = false }
}

function isValidLnAddress(addr) { return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(addr) }
function openChildForm(child) {
  if (child) {
    childForm.id = child.id; childForm.name = child.name
    childForm.payout_method = child.payout_method === 'voucher' ? 'voucher' : 'ln_address'
    childForm.ln_address = (child.ln_address && child.ln_address !== 'string') ? child.ln_address : ''
  } else {
    childForm.id = null; childForm.name = ''; childForm.payout_method = 'ln_address'; childForm.ln_address = ''
  }
  childForm.error = ''; childForm.saving = false; childForm.show = true
}
async function saveChild() {
  childForm.error = ''; childForm.saving = true
  const payload = { name: childForm.name.trim(), payout_method: childForm.payout_method, ln_address: childForm.payout_method === 'ln_address' ? childForm.ln_address.trim() : null }
  try {
    if (childForm.id) { await updateChild(childForm.id, payload); showToast('Uloženo ✓', 'ok') }
    else              { await createChild(payload); showToast('Dítě přidáno ✓', 'ok') }
    childForm.show = false; await loadAll()
    if (activeChildren.value.length > 0 && !selectedChild.value) await loadPayoutHistory(activeChildren.value[0])
  } catch (e) { childForm.error = e.message }
  finally { childForm.saving = false }
}

// ── PIN dítěte ──────────────────────────────────────────────────────────────
function openChildPin(child) {
  childPinForm.child = child
  childPinForm.pin = ''
  childPinForm.error = ''
  childPinForm.saving = false
  childPinForm.show = true
}
async function saveChildPin() {
  if (!/^\d{4,6}$/.test(childPinForm.pin) || childPinForm.saving) return
  childPinForm.error = ''; childPinForm.saving = true
  try {
    await setChildPin(childPinForm.child.id, childPinForm.pin)
    showToast(`PIN pro ${childPinForm.child.name} uložen ✓`, 'ok')
    childPinForm.show = false; childPinForm.pin = ''
    await loadAll()
  } catch (e) { childPinForm.error = e.message }
  finally { childPinForm.saving = false }
}
async function removeChildPin() {
  if (childPinForm.saving) return
  if (!confirm(`Odebrat PIN dítěti ${childPinForm.child.name}? Pak se bude přihlašovat jen výběrem jména.`)) return
  childPinForm.error = ''; childPinForm.saving = true
  try {
    await clearChildPin(childPinForm.child.id)
    showToast(`PIN pro ${childPinForm.child.name} odebrán`, 'warn')
    childPinForm.show = false; childPinForm.pin = ''
    await loadAll()
  } catch (e) { childPinForm.error = e.message }
  finally { childPinForm.saving = false }
}

async function deactivate(child) {
  if (!confirm(`Opravdu deaktivovat ${child.name}?`)) return
  try { await deactivateChild(child.id); showToast(`${child.name} deaktivován`, 'warn'); await loadAll() }
  catch (e) { showToast(e.message, 'err') }
}
async function activate(child) {
  if (!confirm(`Aktivovat ${child.name}?`)) return
  try { await activateChild(child.id); showToast(`${child.name} aktivován ✓`, 'ok'); await loadAll() }
  catch (e) { showToast(e.message, 'err') }
}
function confirmDelete(child) { deleteModal.child = child; deleteModal.error = ''; deleteModal.deleting = false; deleteModal.show = true }
async function doDelete() {
  deleteModal.deleting = true; deleteModal.error = ''
  try { await deleteChild(deleteModal.child.id); showToast(`${deleteModal.child.name} smazán`, 'warn'); deleteModal.show = false; await loadAll() }
  catch (e) { deleteModal.error = e.message }
  finally { deleteModal.deleting = false }
}

function openTaskForm(task) {
  if (task) {
    taskForm.id = task.id; taskForm.title = task.title; taskForm.reward_czk = task.reward_czk
    taskForm.daily_limit = task.daily_limit ?? 1; taskForm.weekly_limit = task.weekly_limit ?? 0
    // FIX: API vrací pole 'shared' (ne 'is_shared')
    taskForm.is_shared = task.shared ?? false
    taskForm.active = task.active
  } else {
    taskForm.id = null; taskForm.title = ''; taskForm.reward_czk = 5
    taskForm.daily_limit = 1; taskForm.weekly_limit = 0
    taskForm.is_shared = false
    taskForm.active = true
  }
  taskForm.error = ''; taskForm.saving = false; taskForm.show = true
}
async function saveTask() {
  taskForm.error = ''; taskForm.saving = true
  const payload = {
    title: taskForm.title.trim(),
    reward_czk: taskForm.reward_czk,
    daily_limit: taskForm.daily_limit,
    weekly_limit: taskForm.weekly_limit,
    // FIX: backend očekává klíč 'shared', ne 'is_shared'
    shared: taskForm.is_shared,
    ...(taskForm.id ? { active: taskForm.active } : {})
  }
  try {
    if (taskForm.id) { await updateTask(taskForm.id, payload); showToast('Úkol upraven ✓', 'ok') }
    else             { await createTask(payload); showToast('Úkol přidán ✓', 'ok') }
    taskForm.show = false; await loadAll()
  } catch (e) { taskForm.error = e.message }
  finally { taskForm.saving = false }
}
async function removeTask(task) {
  if (!confirm(`Smazat úkol "${task.title}"?`)) return
  try { const res = await deleteTask(task.id); showToast(typeof res === 'object' ? res.detail : res || 'Smazáno', 'warn'); await loadAll() }
  catch (e) { showToast(e.message, 'err') }
}

function childName(id) { return children.value.find(c => c.id === id)?.name || `#${id}` }
function fmt(dt) { return dt ? new Date(dt).toLocaleDateString('cs-CZ', { day: '2-digit', month: '2-digit', year: 'numeric' }) : '–' }
function fmtDateTime(dt) {
  if (!dt) return '–'
  const d = new Date(dt)
  return d.toLocaleDateString('cs-CZ', { day:'2-digit', month:'2-digit', year:'numeric' }) + ' ' + d.toLocaleTimeString('cs-CZ', { hour:'2-digit', minute:'2-digit' })
}
function statusLabel(s) { return { open:'Otevřeno', paid:'Zaplaceno', failed:'Chyba' }[s] || s }

async function approve(c) { try { await approveCompletion(c.id); showToast('Schváleno ✓', 'ok'); await loadAll() } catch (e) { showToast(e.message, 'err') } }
async function reject(c)  { try { await rejectCompletion(c.id);  showToast('Zamítnuto', 'warn'); await loadAll() } catch (e) { showToast(e.message, 'err') } }

function startPay(child) {
  const bal  = balances[child.id]
  const dest = (child.payout_method === 'ln_address' && child.ln_address && child.ln_address !== 'string') ? `Lightning adresu ${child.ln_address}` : 'LNURL-withdraw voucher (QR kód)'
  modal.value = { show: true, action: 'pay', target: child, title: `Výplata – ${child.name}`, message: `Odeslat ${bal.total_sats} sats (${bal.total_czk} CZK) na ${dest}?` }
}
async function onPinConfirm(pin) {
  const { action, target } = modal.value
  try {
    await parentLogin(pin)
    if (action === 'pay') {
      paying[target.id] = true
      const result = await payChild(target.id)
      paying[target.id] = false
      if (result.payout_method === 'voucher') await _fetchAndShowQr(result.id)
      else showToast(`Odesláno ⚡ ${result.total_sats} sats`, 'ok')
      await loadPayoutHistory(target)
    }
    modal.value.show = false; await loadAll()
  } catch (e) { paying[modal.value.target?.id] = false; pinModalRef.value?.setError(e.message) }
}
async function checkStatus(payout) {
  checking[payout.id] = true
  try { const res = await getPayoutStatus(payout.id); if (res.lnbits_confirmed === true) showToast('✓ LNbits potvrzuje platbu','ok'); else if (res.lnbits_confirmed === false) showToast('⚠️ Nezaplaceno','warn'); else showToast('LNbits nedostupné','warn') }
  catch (e) { showToast(e.message,'err') }
  finally { checking[payout.id] = false }
}
async function showVoucherQr(payout) {
  loadingQr[payout.id] = true
  try { await _fetchAndShowQr(payout.id) } catch (e) { showToast(e.message,'err') }
  finally { loadingQr[payout.id] = false }
}
async function _fetchAndShowQr(payoutId) {
  const data = await getVoucherQr(payoutId)
  qrModal.value = { show: true, qr: data.qr_png_base64, lnurl: data.lnurl }
}
function showToast(msg, type = 'ok') {
  toast.value = { show: true, msg, type }
  setTimeout(() => { toast.value.show = false }, 3000)
}
</script>

<style scoped>
.login-card { max-width: 400px; margin: 3rem auto; text-align: center; }
.login-card h2 { margin-bottom: 0.5rem; }
.pin-form { display: flex; gap: 0.75rem; margin-top: 1.25rem; justify-content: center; }
.pin-input {
  padding: 0.5rem 1rem;
  border: 2px solid var(--input-border);
  border-radius: 8px;
  font-size: 1.1rem;
  width: 140px;
  text-align: center;
  letter-spacing: 0.2em;
  background: var(--input-bg);
  color: var(--text);
}
.pin-input:focus { outline: none; border-color: var(--accent); }
.child-pin-input { text-align: center; letter-spacing: 0.4em; font-size: 1.3rem; }
.error-msg { color: var(--accent); margin-top: 0.5rem; font-size: 0.9rem; }
.warning-text { color: var(--warn-text); font-weight: 600; }

.rate-card {
  background: var(--navy);
  color: var(--navy-text);
  font-size: 0.9rem;
  padding: 0.7rem 1.5rem;
  border-radius: 12px;
  margin-bottom: 1.5rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border: 1px solid var(--border);
}
.rate-values { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
.rate-sep { color: var(--text-faint); }
.logout-btn { font-size: 0.8rem; padding: 0.25rem 0.75rem; }

.section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
.section-header h2 { margin: 0; }
.section-hint { font-size: 0.8rem; color: var(--text-muted); margin: 0 0 0.6rem; }
.muted  { color: var(--text-muted); font-style: italic; }
.empty  { color: var(--text-muted); font-style: italic; padding: 1rem 0; }
.inactive td { opacity: 0.45; }
.ln-addr { font-size: 0.85rem; color: var(--ln-color); font-weight: 500; }
.addr { font-size: 0.8rem; color: var(--text-muted); }
.voucher-label { color: var(--warn-text); }

.table-scroll { max-height: 320px; overflow-y: auto; border-radius: 8px; border: 1px solid var(--scroll-border); }
.table-scroll-sm { max-height: 240px; }
.table-scroll thead th { position: sticky; top: 0; background: var(--table-head-bg); z-index: 1; box-shadow: var(--sticky-shadow); }
.table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.table th { text-align: left; padding: 0.5rem; border-bottom: 2px solid var(--border-strong); color: var(--text-muted); }
.table td { padding: 0.5rem; border-bottom: 1px solid var(--table-row-sep); vertical-align: middle; color: var(--text); }
.actions { display: flex; gap: 0.4rem; flex-wrap: nowrap; align-items: center; }
.submitted-date { font-size: 0.85rem; color: var(--text-muted); white-space: nowrap; }

.btn-xs {
  font-size: 0.78rem;
  padding: 0.2rem 0.45rem;
  line-height: 1.4;
}

.child-payout-row { display: flex; align-items: center; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid var(--border); gap: 1rem; }
.child-payout-row:last-child { border-bottom: none; }
.child-info { display: flex; flex-direction: column; gap: 0.2rem; flex: 1; min-width: 0; }
.child-tabs { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 1rem; }

/* Payout breakdown */
.payout-breakdown {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.3rem 0.5rem;
  font-size: 0.85rem;
  color: var(--text-muted);
  margin-top: 0.1rem;
}
.pb-item {
  display: flex;
  flex-direction: column;
  gap: 0.05rem;
}
.pb-label {
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-faint);
  line-height: 1;
}
.pb-val {
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--text);
}
.pb-val--bonus { color: var(--success-text, #4caf50); }
.pb-val--total { color: var(--accent); font-size: 0.95rem; }
.pb-item--total .pb-label { color: var(--text-muted); }
.pb-sep {
  font-size: 0.9rem;
  color: var(--text-faint);
  font-weight: 700;
  align-self: flex-end;
  padding-bottom: 0.05rem;
}

.child-payout-row .btn { white-space: nowrap; flex-shrink: 0; }

.overlay { position: fixed; inset: 0; background: rgba(0,0,0,.6); display: flex; align-items: center; justify-content: center; z-index: 100; }
.modal {
  background: var(--surface);
  color: var(--text);
  border-radius: 16px;
  padding: 2rem;
  width: 90%;
  max-width: 440px;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  max-height: 90vh;
  overflow-y: auto;
  border: 1px solid var(--border);
  box-shadow: var(--shadow-md);
}
.modal-wide   { max-width: 580px; }
.modal-danger { border: 2px solid var(--danger-text); }
.modal-danger h3 { color: var(--danger-text); }

.form-label { font-size: 0.85rem; font-weight: 600; color: var(--text-muted); margin-bottom: 0; }
.form-input {
  padding: 0.5rem 0.75rem;
  border: 2px solid var(--input-border);
  border-radius: 8px;
  font-size: 1rem;
  width: 100%;
  background: var(--input-bg);
  color: var(--text);
}
.form-input:focus { outline: none; border-color: var(--accent); }
.form-input.input-error { border-color: var(--danger-text); }

.radio-group { display: flex; flex-direction: column; gap: 0.4rem; }
.radio-option {
  display: flex; align-items: center; gap: 0.5rem;
  padding: 0.6rem 0.9rem;
  border: 2px solid var(--border);
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.95rem;
  transition: border-color .15s;
  color: var(--text);
}
.radio-option.active { border-color: var(--accent); background: var(--accent-bg); }
.radio-option input[type=radio] { accent-color: var(--accent); }

.field-hint { font-size: 0.8rem; color: var(--text-muted); margin: 0; }
.field-hint.error { color: var(--danger-text); }
.field-hint code { background: var(--surface-2); padding: 0.1rem 0.3rem; border-radius: 4px; font-size: 0.8rem; color: var(--text); }
.modal-actions { display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 0.5rem; }

.limit-options { display: flex; gap: 0.4rem; flex-wrap: wrap; }
.limit-badge { font-size: 0.8rem; padding: 0.15rem 0.6rem; border-radius: 9999px; background: var(--limit-day-bg); color: var(--limit-day-txt); font-weight: 500; }
.limit-badge-week { background: var(--limit-wk-bg); color: var(--limit-wk-txt); }

/* Shared toggle */
.shared-toggle-row { display: flex; flex-direction: column; gap: 0.3rem; }
.shared-toggle-label { display: flex; align-items: center; justify-content: space-between; cursor: pointer; }
.toggle-btn {
  position: relative;
  width: 44px; height: 24px;
  border-radius: 9999px;
  background: var(--border);
  border: none;
  cursor: pointer;
  transition: background 0.2s;
  flex-shrink: 0;
}
.toggle-btn.toggle-on { background: var(--accent); }
.toggle-thumb {
  position: absolute;
  top: 3px; left: 3px;
  width: 18px; height: 18px;
  border-radius: 50%;
  background: #fff;
  transition: transform 0.2s;
  box-shadow: 0 1px 3px rgba(0,0,0,.25);
}
.toggle-btn.toggle-on .toggle-thumb { transform: translateX(20px); }

/* Shared badge */
.badge-shared {
  font-size: 0.78rem;
  padding: 0.15rem 0.55rem;
  border-radius: 9999px;
  background: var(--accent-bg, rgba(99,102,241,.15));
  color: var(--accent);
  font-weight: 600;
}

/* Streak modal tabs */
.streak-tabs {
  display: flex; gap: 0.25rem;
  border-bottom: 2px solid var(--border);
  margin-bottom: 0.75rem;
}
.streak-tab {
  padding: 0.35rem 0.85rem;
  border: none; background: none;
  color: var(--text-muted);
  font-size: 0.85rem; font-weight: 500;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  margin-bottom: -2px;
  border-radius: 4px 4px 0 0;
  transition: color 0.15s, border-color 0.15s;
}
.streak-tab:hover { color: var(--text); }
.streak-tab.active { color: var(--accent); border-bottom-color: var(--accent); }

.streak-rows { display: flex; flex-direction: column; gap: 0.4rem; margin-bottom: 0.5rem; }
.streak-row-edit {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-wrap: nowrap;
}
.streak-inp { width: 80px; min-width: 60px; flex-shrink: 0; padding: 0.4rem 0.5rem; font-size: 0.9rem; }
.streak-inp-label { flex: 1; min-width: 100px; padding: 0.4rem 0.5rem; font-size: 0.9rem; }
.streak-arrow { color: var(--text-muted); font-size: 0.85rem; flex-shrink: 0; white-space: nowrap; }

/* Emoji picker */
.emoji-wrap { position: relative; flex-shrink: 0; }
.emoji-btn {
  min-width: 3.2rem;
  width: auto;
  height: 2.8rem;
  padding: 0 0.6rem;
  border: 2px solid var(--input-border);
  border-radius: 8px;
  background: var(--input-bg);
  cursor: pointer;
  font-size: 1.4rem;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: border-color .15s;
  white-space: nowrap;
  overflow: visible;
}
.emoji-btn:hover { border-color: var(--accent); }
.emoji-picker {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  z-index: 200;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  box-shadow: var(--shadow-md);
  width: 260px;
  padding: 0.5rem;
}
.emoji-picker-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 0 0.25rem 0.4rem;
  border-bottom: 1px solid var(--border);
  margin-bottom: 0.4rem;
}
.emoji-picker-title { font-size: 0.8rem; font-weight: 600; color: var(--text-muted); }
.emoji-picker-close {
  background: none; border: none; cursor: pointer;
  font-size: 1rem; color: var(--text-muted); line-height: 1; padding: 0 0.25rem;
}
.emoji-picker-close:hover { color: var(--text); }
.emoji-picker-grid {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 2px;
}
.emoji-option {
  background: none; border: none; cursor: pointer;
  font-size: 1.3rem; padding: 0.3rem; border-radius: 6px;
  transition: background 0.1s;
  line-height: 1;
  white-space: nowrap;
  overflow: visible;
}
.emoji-option:hover { background: var(--accent-bg); }

.badge { font-size: 0.8rem; padding: 0.2rem 0.6rem; border-radius: 9999px; font-weight: 600; }
.badge-paid   { background: var(--success-bg); color: var(--success-text); }
.badge-failed { background: var(--danger-bg);  color: var(--danger-text); }
.badge-open   { background: var(--warn-bg);    color: var(--warn-text); }
.method-badge { font-size: 0.78rem; padding: 0.1rem 0.5rem; border-radius: 9999px; background: var(--surface-2); color: var(--text-muted); font-weight: 500; }
.method-badge.ln_address { background: var(--ln-bg); color: var(--ln-color); }
.method-badge.voucher    { background: var(--warn-bg); color: var(--warn-text); }

.qr-modal {
  background: var(--surface); color: var(--text); border-radius: 16px; padding: 2rem;
  display: flex; flex-direction: column; align-items: center; gap: 1rem;
  border: 1px solid var(--border); box-shadow: var(--shadow-md);
  max-width: 340px; width: 90%;
}
.qr-img { border-radius: 8px; border: 2px solid var(--border); }
.qr-hint { font-size: 0.9rem; color: var(--text-muted); text-align: center; }
.lnurl-str { font-size: 0.65rem; color: var(--text-faint); word-break: break-all; text-align: center; max-width: 280px; }

.toast {
  position: fixed; bottom: 1.5rem; right: 1.5rem; z-index: 999;
  padding: 0.7rem 1.25rem; border-radius: 10px; font-size: 0.95rem; font-weight: 500;
  box-shadow: var(--shadow-md); animation: slideIn 0.2s ease;
}
.toast-ok   { background: var(--success-bg); color: var(--success-text); }
.toast-warn { background: var(--warn-bg);    color: var(--warn-text); }
.toast-err  { background: var(--danger-bg);  color: var(--danger-text); }
@keyframes slideIn { from { opacity:0; transform:translateY(8px) } to { opacity:1; transform:translateY(0) } }
</style>

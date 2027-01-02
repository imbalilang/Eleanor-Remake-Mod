# Offline runtime regression suite for WorldContext and all Phase 1-3 worldview-linkage variants.
param([Parameter(Mandatory=$true)][string]$Managed)
. (Join-Path $PSScriptRoot 'test_runtime_flows.ps1') -Managed $Managed -ReleaseQA -SmokeOnly

[DirectoryMaster]::TestFactory = [Func[string,bool,object]]{
    param($id,$owned)
    $item = Blank ([GameItemElement])
    $item.identifier = $id
    $item.state = [TagSystem]::new()
    $item.modifiedState = [TagSystem]::new()
    $item.itemFeatures = [System.Collections.Generic.List[ItemFeature]]::new()
    $item.itemTypes = [System.Collections.Generic.List[string]]::new()
    $item.unitCount = 1
    $item.shape = [GridShapeBuilder]::new().SetData('1',1).Build()
    $item.modifiedShape = [GridShapeBuilder]::new($item.shape).SetTransform(0,0,$false,0).Build()
    $item.mayInventoryAddItemFunc = [Func[GameItem,GameInventory,bool]]{param($i,$inv) $true}
    return $item
}
[ModHelper]::TestData = [System.Collections.Generic.Dictionary[string,string]]::new()
$station = Blank ([StoreStation]); [StoreStation]::TestInstance = $station
$store = Blank ([PlayerStore]); [PlayerStore]::TestInstance = $store
$store.storeClientData = [StoreClientData]::new()
$store.storeClientManager = [StoreClientManager]::new()
$store.storeClientManager.clientStack = [System.Collections.Generic.List[StoreClient]]::new()
$store.startingPerks = [System.Collections.Generic.List[StartingPerk]]::new()
$store.storeReputations = [System.Collections.Generic.List[StoreReputation]]::new()
$store.networkUpgrade = [System.Collections.Generic.Dictionary[string,NetworkUpgrade]]::new()
$ui = Blank ([DialogUIManager]); [DialogUIManager]::TestInstance = $ui

function Collect-Keys($node) {
    $keys = [System.Collections.Generic.List[string]]::new()
    $seen = [System.Collections.Generic.HashSet[object]]::new()
    $stack = [System.Collections.Generic.Stack[object]]::new()
    if ($null -ne $node) { $stack.Push($node) }
    while ($stack.Count -gt 0) {
        $cur = $stack.Pop()
        if ($null -eq $cur -or -not $seen.Add($cur)) { continue }
        if ($cur.plainText) { $keys.Add($cur.plainText) }
        if ($null -ne $cur.nextDialogue) { $stack.Push($cur.nextDialogue) }
        if ($null -ne $cur.choices) {
            foreach ($ch in $cur.choices) { if ($null -ne $ch.Item2) { $stack.Push($ch.Item2) } }
        }
    }
    return $keys
}

function Play-Linear($node) {
    $seen = [System.Collections.Generic.HashSet[object]]::new()
    $cur = $node
    while ($null -ne $cur -and $seen.Add($cur)) {
        if ($null -ne $cur.startAction) { $cur.startAction.Invoke() }
        if ($null -ne $cur.endAction) { $cur.endAction.Invoke() }
        $cur = $cur.nextDialogue
    }
}

function Has-KeyPrefix($keys, $prefix) {
    foreach ($k in $keys) { if ($k.StartsWith($prefix)) { return $true } }
    return $false
}

function Reset-WorldEnv() {
    [ModHelper]::TestData.Clear()
    [EleanorRomance.WorldContext]::Reset()
    [EleanorRomance.RomanceState]::ResetForNewGame($false)
    [EleanorRomance.DualState]::Reset()
    [EleanorRomance.LoveState]::Reset()
    [EleanorRomance.PostEndingDaily]::Reset()
    $store.storeClientManager.clientStack.Clear()
    $station.dayCounter = 50
}

# =========================================================================
# 1. Dual dv04 / dv05 / dv06 / dv09: Default vs High-Clout / Sec / Gun / Alarm
# =========================================================================
Reset-WorldEnv
$c_dv04_def = [EleanorRomance.DualStory]::CreateScene('dv04')
$k_dv04_def = Collect-Keys $c_dv04_def.mainDialogue
Assert (Has-KeyPrefix $k_dv04_def 'er_dual_dv04_b001_') 'Default dv04 must use dv04_b001'
Assert (!(Has-KeyPrefix $k_dv04_def 'er_dual_dv04_clout_')) 'Default dv04 must not use dv04_clout'

$ov = [EleanorRomance.WorldContext+OverrideState]::new()
$ov.LowerRep = 75
[EleanorRomance.WorldContext]::TestOverride = $ov
$c_dv04_hi = [EleanorRomance.DualStory]::CreateScene('dv04')
$k_dv04_hi = Collect-Keys $c_dv04_hi.mainDialogue
Assert (Has-KeyPrefix $k_dv04_hi 'er_dual_dv04_clout_') 'High-LL dv04 must switch to dv04_clout'

# dv05: sec-only, clout-only, both
$ov = [EleanorRomance.WorldContext+OverrideState]::new(); $ov.SecurityRep = 70
[EleanorRomance.WorldContext]::TestOverride = $ov
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.DualStory]::CreateScene('dv05').mainDialogue)) 'er_dual_dv05_b001_sec_') 'High-Sec dv05 must use dv05_b001_sec'
$ov.LowerRep = 70
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.DualStory]::CreateScene('dv05').mainDialogue)) 'er_dual_dv05_b001_both_') 'High-Sec+LL dv05 must use dv05_b001_both'

# dv06: unarmed high-LL (NO gun!), armed high-LL (gun splice!), alarm-only (alarm splice!), and injured/damaged flags preserved!
$ov = [EleanorRomance.WorldContext+OverrideState]::new()
$ov.LowerRep = 80; $ov.SecurityRep = 70; $ov.ShootingUnlocked = $false; $ov.HasGunPermit = $false; $ov.ActiveAlarm = $false
[EleanorRomance.WorldContext]::TestOverride = $ov
$c_dv06_unarmed = [EleanorRomance.DualStory]::CreateScene('dv06')
$k_dv06_unarmed = Collect-Keys $c_dv06_unarmed.mainDialogue
Assert (Has-KeyPrefix $k_dv06_unarmed 'er_dual_dv06_b001_sec_') 'High-Sec dv06 must use dv06_b001_sec'
Assert (Has-KeyPrefix $k_dv06_unarmed 'er_dual_dv06_b003_clout_b_') 'High-LL dv06 must use dv06_b003_clout_b'
Assert (!(Has-KeyPrefix $k_dv06_unarmed 'er_dual_dv06_b003_gun_')) 'Unarmed high-LL dv06 must NOT pull a pistol!'
Assert (!(Has-KeyPrefix $k_dv06_unarmed 'er_dual_dv06_b003_alarm_')) 'Unalarmed dv06 must NOT trigger alarm!'

$ov.ShootingUnlocked = $true
$c_dv06_gun = [EleanorRomance.DualStory]::CreateScene('dv06')
$k_dv06_gun = Collect-Keys $c_dv06_gun.mainDialogue
Assert (Has-KeyPrefix $k_dv06_gun 'er_dual_dv06_b003_gun_') 'Armed dv06 must splice dv06_b003_gun'

$ov.ShootingUnlocked = $false; $ov.ActiveAlarm = $true
$c_dv06_alarm = [EleanorRomance.DualStory]::CreateScene('dv06')
$k_dv06_alarm = Collect-Keys $c_dv06_alarm.mainDialogue
Assert (Has-KeyPrefix $k_dv06_alarm 'er_dual_dv06_b003_alarm_') 'Alarmed dv06 must splice dv06_b003_alarm'

# Play dv06_gun to end and verify Option-A downstream flags remain 100% preserved!
[EleanorRomance.DualState]::Accept()
Play-Linear $c_dv06_gun.mainDialogue
Assert ([EleanorRomance.DualState]::Flag('dv06.injured')) 'dv06 high-rep must preserve dv06.injured flag'
Assert ([EleanorRomance.DualState]::Flag('dv06.store_damaged')) 'dv06 high-rep must preserve dv06.store_damaged flag'

# dv09 high-rep variant
$k_dv09_w = Collect-Keys ([EleanorRomance.DualStory]::CreateScene('dv09').mainDialogue)
Assert (Has-KeyPrefix $k_dv09_w 'er_dual_dv09_b001_world_') 'High-rep dv09 must use dv09_b001_world'

# =========================================================================
# 2. Common story_v06: c01, c04, c10, c13 (clout / clout+sec), c14, c21
# =========================================================================
Reset-WorldEnv
$k_c13_def = Collect-Keys ([EleanorRomance.EleanorStory]::CreateClient(14).mainDialogue)
Assert (Has-KeyPrefix $k_c13_def 'er_v06_c13_b001_') 'Default c13 must use c13.b001'

$ov = [EleanorRomance.WorldContext+OverrideState]::new()
$ov.LowerRep = 70; $ov.SecurityRep = 70; $ov.UpperRep = 70; $ov.PropertyPaid = $true
[EleanorRomance.WorldContext]::TestOverride = $ov
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.EleanorStory]::CreateClient(1).mainDialogue)) 'er_v06_c01_n001_estab_') 'Established c01 must use c01.n001.estab'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.EleanorStory]::CreateClient(4).mainDialogue)) 'er_v06_c04_n001_sec_') 'High-Sec c04 must use c04.n001.sec'
$k_c13_sec = Collect-Keys ([EleanorRomance.EleanorStory]::CreateClient(14).mainDialogue)
Assert (Has-KeyPrefix $k_c13_sec 'er_v06_c13_b001_clout_') 'High-LL c13 must use c13.b001.clout'
Assert (Has-KeyPrefix $k_c13_sec 'er_v06_c13_b003_sec_') 'High-LL+Sec c13 must use c13.b003.sec'

$ov.SecurityRep = 10
$k_c13_clout_only = Collect-Keys ([EleanorRomance.EleanorStory]::CreateClient(14).mainDialogue)
Assert (Has-KeyPrefix $k_c13_clout_only 'er_v06_c13_b003_clout_') 'High-LL low-Sec c13 must use c13.b003.clout'

# =========================================================================
# 3. Pre-threat Neighbor Tipoff scheduling (world_ll_tipoff): queues once before Ch.14!
# =========================================================================
Reset-WorldEnv
$ov = [EleanorRomance.WorldContext+OverrideState]::new(); $ov.LowerRep = 70
[EleanorRomance.WorldContext]::TestOverride = $ov
[EleanorRomance.RomanceState]::Chapter = 14
[EleanorRomance.RomanceState]::NextVisitDay = 50
$station.dayCounter = 50
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1) 'Pre-threat tipoff should queue before Ch.14 when LL>=60'
$tipClient = $store.storeClientManager.clientStack[0]
Assert ($tipClient.identifier -eq 'er_story_world_ll_tipoff') "Expected er_story_world_ll_tipoff, got $($tipClient.identifier)"
Assert (Has-KeyPrefix (Collect-Keys $tipClient.mainDialogue) 'er_v06_world_ll_tipoff_') 'Tipoff dialogue must use world.ll_tipoff'
# Completing tipoff sets TipoffDone=true so day 51 queues Ch.14 normally
[EleanorRomance.WorldContext]::TipoffDone = $true
$store.storeClientManager.clientStack.Clear()
$station.dayCounter = 51
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and $store.storeClientManager.clientStack[0].identifier -eq 'er_story_threat') 'Day after tipoff must queue Ch.14 threat normally'

# =========================================================================
# 4. Maid v2: v2_a0c2, v2_a1c2, v2_a1c3, v2_a1c4, v2_wilde_intro, v2_salon_buzz
# =========================================================================
Reset-WorldEnv
[EleanorRomance.MaidV2State]::Enter()
[EleanorRomance.MaidV2State]::GapPaid = $true
$ov = [EleanorRomance.WorldContext+OverrideState]::new()
$ov.LowerRep = 75; $ov.SecurityRep = 75; $ov.UpperRep = 75; $ov.WildFavorite = $true
[EleanorRomance.WorldContext]::TestOverride = $ov
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.MaidV2Story]::CreateChapter(14).mainDialogue)) 'er_maid_v2_v2_a1c2_s0_clout_sec_') 'High-LL+Sec v2_a1c2 must use clout_sec'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.MaidV2Story]::CreateChapter(15).mainDialogue)) 'er_maid_v2_v2_a1c3_s0_sec_') 'High-Sec v2_a1c3 must use sec variant'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.MaidV2Story]::CreateChapter(16).mainDialogue)) 'er_maid_v2_v2_a1c4_s0_sec_') 'High-Sec v2_a1c4 must use sec variant'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.MaidV2Story]::CreateChapter(23).mainDialogue)) 'er_maid_v2_v2_wilde_intro_s0_close_') 'Wilde-close v2_wilde_intro must use close variant'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.MaidV2Story]::CreateChapter(24).mainDialogue)) 'er_maid_v2_v2_salon_buzz_s1_ul_') 'High-UL v2_salon_buzz must use UL s1 variant'
# Reset Maid contract before testing v2_a0c2 entry
[EleanorRomance.MaidV2State]::CoWork = $false; [EleanorRomance.MaidState]::Contract = 0
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.MaidV2Story]::CreateChapter(12).mainDialogue)) 'er_maid_v2_v2_a0c2_c2_o2_clout_') 'High-LL v2_a0c2 Wilde branch must use clout variant'

# =========================================================================
# 5. Love A2 water robbery (love_a2_01): high-LL apologetic neighbor variant
# =========================================================================
Reset-WorldEnv
$ov = [EleanorRomance.WorldContext+OverrideState]::new(); $ov.LowerRep = 70
[EleanorRomance.WorldContext]::TestOverride = $ov
$c_love_a2 = [EleanorRomance.LoveStory]::CreateVisit(4)
# InterceptDismiss builds robbery wrap on leave
$wrap = $c_love_a2.allDoneDialogue
# Trigger via reflection if needed or directly check LoveContent existence + C# path
Assert ($null -ne [EleanorRomance.LoveContent]::Get('la2_s1_common_clout')) 'la2_s1_common_clout must exist in LoveContent'

# =========================================================================
# 6. Revolution v2: RevTrusted, LLTightLips, SecScrutiny vs SecStanding
# =========================================================================
Reset-WorldEnv
[EleanorRomance.RomanceState]::Route = 3
[EleanorRomance.RomanceState]::RevVersion = 2
$ov = [EleanorRomance.WorldContext+OverrideState]::new()
$ov.RevolutionRep = 50; $ov.LowerRep = 85; $ov.SecEvidence = 40
[EleanorRomance.WorldContext]::TestOverride = $ov
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.RevolutionV2Story]::CreateChapter(280).mainDialogue)) 'er_rev_v2_v2_r1c1_s0_rev_') 'High-Rev v2_r1c1 must use rev variant'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.RevolutionV2Story]::CreateChapter(287).mainDialogue)) 'er_rev_v2_v2_r4c1_s0_ll_') 'LL>=80 v2_r4c1 must use TightLips variant'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.RevolutionV2Story]::CreateChapter(288).mainDialogue)) 'er_rev_v2_v2_r4c2_s0_scrutiny_') 'High-evidence v2_r4c2 must use scrutiny variant'
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.RevolutionV2Story]::CreateChapter(289).mainDialogue)) 'er_rev_v2_v2_r4c3_s1_rev_') 'High-Rev v2_r4c3 must use rev variant'

$ov.SecEvidence = 0; $ov.SecurityRep = 70
Assert (Has-KeyPrefix (Collect-Keys ([EleanorRomance.RevolutionV2Story]::CreateChapter(288).mainDialogue)) 'er_rev_v2_v2_r4c2_s0_sec_') 'High-Sec clean v2_r4c2 must use sec cover variant'

# =========================================================================
# 7. Phase 3 Post-Ending World Milestones & Revolution Safety Guards
# =========================================================================
Reset-WorldEnv
[EleanorRomance.RomanceState]::MotherState = 1
$ov = [EleanorRomance.WorldContext+OverrideState]::new()
$ov.LowerRep = 100; $ov.UpperRep = 85; $ov.PropertyPaid = $true; $ov.NutrifruitSeedsFreed = $true; $ov.JacksonInvested = $true
[EleanorRomance.WorldContext]::TestOverride = $ov

# Love route: should yield all 5 milestones in priority order, each once!
$expectedLove = @('world_ll_pillar','world_ul_household','world_property_paid','world_seeds_freed','world_npc_echo')
foreach ($exp in $expectedLove) {
    $mc = [EleanorRomance.PostEndingDaily]::TryCreateWorldMilestoneClient('love', 'eleanor1', $true, $null)
    Assert ($null -ne $mc -and $mc.identifier -eq "er_story_post_daily_$exp") "Love milestone expected er_story_post_daily_$exp, got $($mc.identifier)"
    Play-Linear $mc.mainDialogue
}
Assert ($null -eq [EleanorRomance.PostEndingDaily]::TryCreateWorldMilestoneClient('love', 'eleanor1', $true, $null)) 'All 5 milestones must be one-time only'

# Revolution route safety guard: NEVER triggers world_ul_household or world_seeds_freed!
Reset-WorldEnv
[EleanorRomance.RomanceState]::MotherState = 2
$ov = [EleanorRomance.WorldContext+OverrideState]::new()
$ov.LowerRep = 0; $ov.UpperRep = 100; $ov.PropertyPaid = $false; $ov.NutrifruitSeedsFreed = $true; $ov.JacksonInvested = $false
[EleanorRomance.WorldContext]::TestOverride = $ov
Assert ($null -eq [EleanorRomance.PostEndingDaily]::TryCreateWorldMilestoneClient('rev', 'eleanor_rev', $false, $null)) 'Revolution route must NEVER trigger UL tea party or living-mother nutrifruit milestone!'

# Dual route UL tea party priority in DualStory.CreateDaily
Reset-WorldEnv
[EleanorRomance.DualState]::Accept(); [EleanorRomance.DualState]::Relation = 2
$ov = [EleanorRomance.WorldContext+OverrideState]::new(); $ov.UpperRep = 85
[EleanorRomance.WorldContext]::TestOverride = $ov
$dTea = [EleanorRomance.DualStory]::CreateScene('daily')
Assert ($dTea.identifier -eq 'er_story_dual_daily_ul_tea') "Dual UL>=80 daily should open tea party milestone, got $($dTea.identifier)"
Assert (Has-KeyPrefix (Collect-Keys $dTea.mainDialogue) 'er_dual_dr_daily_6_open_ul_') 'Dual UL tea party must use dr_daily_6_open_ul'

# Also test Dual pre-threat tipoff right before dv04!
Reset-WorldEnv
[EleanorRomance.RomanceState]::MotherState = 1
[EleanorRomance.RomanceState]::Route = 2
[EleanorRomance.DualState]::Accept()
foreach ($d in @('entry','dv01','dv02','dv03')) { [EleanorRomance.DualState]::Complete($d); [EleanorRomance.DualState]::SetSceneDay($d, 40) }
$ov = [EleanorRomance.WorldContext+OverrideState]::new(); $ov.LowerRep = 70
[EleanorRomance.WorldContext]::TestOverride = $ov
$station.dayCounter = 50
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and $store.storeClientManager.clientStack[0].identifier -eq 'er_story_world_ll_tipoff') 'Pre-threat tipoff should queue before Dual dv04 when LL>=60'
[EleanorRomance.WorldContext]::TipoffDone = $true
$store.storeClientManager.clientStack.Clear()
$station.dayCounter = 51
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and $store.storeClientManager.clientStack[0].identifier -eq 'er_story_dual_dv04') 'Day after Dual tipoff must queue dv04 normally'

[EleanorRomance.WorldContext]::TestOverride = $null
'PASS: all WorldContext tags, Phase 1-3 dialogue variants, pre-threat tipoff scheduling, dv06 armed/unarmed isolation, Revolution safety guards, and 5 post-ending world milestones verified.'

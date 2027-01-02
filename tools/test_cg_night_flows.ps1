# Tests run in memory against the installed managed DLL. No Unity scene, Workshop files or save slots are touched.
param([string]$Managed=(Join-Path $PSScriptRoot '../../Probably Stolen_Data/Managed'), [string]$ReleasedSnapshots)
. (Join-Path $PSScriptRoot 'test_runtime_flows.ps1') -Managed (Resolve-Path $Managed).Path -ChapterNight -SmokeOnly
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
$modTypes=[EleanorRomance.RomanceState].Assembly
function Hook([string]$owner,[string]$method,[object[]]$arguments=@()) {
    $modTypes.GetType("EleanorRomance.$owner").GetMethod($method,[Reflection.BindingFlags]'Static,Public,NonPublic').Invoke($null,$arguments)
}
$station=Blank ([StoreStation]); [StoreStation]::TestInstance=$station
$store=Blank ([PlayerStore]); [PlayerStore]::TestInstance=$store
$store.nightLogs=[System.Collections.Generic.List[string]]::new();$store.nightLogs.Add('previous report')
$store.healthData=New-Object ($store.GetType().GetField('healthData').FieldType.FullName)
$store.storeClientData=[StoreClientData]::new();$store.storeClientManager=[StoreClientManager]::new()
$store.startingPerks=[System.Collections.Generic.List[StartingPerk]]::new();$store.storeReputations=[System.Collections.Generic.List[StoreReputation]]::new();$store.networkUpgrade=[System.Collections.Generic.Dictionary[string,NetworkUpgrade]]::new()
$shutter=Blank ([StoreShutterButton]); [StoreShutterButton]::NightInstance=$shutter
$bed=Blank ([EndOfDayUIManager]); [EndOfDayUIManager]::NightInstance=$bed
[StoreUIManager]::NightInstance=Blank ([StoreUIManager]);[DialogUIManager]::TestInstance=Blank ([DialogUIManager])
Hook LoveA2Closing set_Enabled @($true)
[StoreShutterButton]::NightClose=[Action]{ if(Hook ChapterCloseShutterPatch Prefix @($shutter)){$counts.close++;$store.storeState='CLOSED';$store.visitLeftTonight=1;$store.storeClientManager.clientStack.Clear()} }
$script:otherModSleepPrefix = $null
[EndOfDayUIManager]::NightSleep=[Action]{
    $run = [bool](Hook ChapterBedtimePatch Prefix @($bed))
    if ($run -and $script:otherModSleepPrefix) { $run = [bool](& $script:otherModSleepPrefix) }
    if ($run) { $counts.sleep++ }
    Hook ChapterBedtimePatch Postfix @($run)
}
[PlayerStore]::NightBell=[Action]{
    if(Hook ChapterDayOffBellPatch Prefix @($store)){
        $q=$store.storeClientManager.clientStack
        if($q.Count -gt 0 -and $q[0].identifier -match '^(er_story_cg_(maid_stage_soundcheck|love_day_promenade)|er_story_v2_v2_a4c3)$'){
            $client=$q[0];$q.RemoveAt(0)
            $instance=Blank ([StoreClientInstance]);$instance.storeClient=$client
            $store.currentClientInstance=$instance
            [DialogUIManager]::TestInstance.currentDialog=$client.mainDialogue
            if($client.mainDialogue.startAction){$client.mainDialogue.startAction.Invoke()}
        }
        $counts.bell++
    }
}
$blackType=[EndOfDayUIManager].GetNestedTypes([Reflection.BindingFlags]'NonPublic,Public') | Where-Object { $_.GetMethods([Reflection.BindingFlags]'NonPublic,Public,Instance').Name -contains '<OnEndDayButtonClick>b__0' }
$blackInstance=Blank $blackType
$beforeBlack=$blackType.GetMethod('<OnEndDayButtonClick>b__0',[Reflection.BindingFlags]'NonPublic,Public,Instance')
$afterBlack=$blackType.GetMethod('<OnEndDayButtonClick>b__1',[Reflection.BindingFlags]'NonPublic,Public,Instance')
[StartOfDayUIManager]::NightInstance=Blank ([StartOfDayUIManager]);$station.storeEventManager=Blank ([StoreEventManager])
[PlayerStore]::NightEndNight=[Action]{$events.Add('night')}
[StoreEventManager]::NightOnDayEnd=[Action]{$events.Add('events')}
[PlayerStore]::NightBeginDay=[Action]{$events.Add('day');$station.dayCounter++;Hook LoveA2NextDayPatch Postfix}
[PlayerStore]::NightSaveGame=[Action]{$events.Add('save');$counts.save++;$script:morningSave=[System.Collections.Generic.Dictionary[string,string]]::new([ModHelper]::TestData)}
[PlayerStore]::NightExecuteGameOver=[Action]{$events.Add('over');[EndOfDayUIManager]::NightGameOver=$true}
[StartOfDayUIManager]::NightOpenUI=[Action]{$events.Add('morning');$counts.morning++;Hook ChapterMorningPatch Postfix}
function Fresh([int]$day,[string]$state='CLOSED') {
    $script:otherModSleepPrefix=$null
    $script:events=[System.Collections.Generic.List[string]]::new();[EndOfDayUIManager]::NightGameOver=$false;[EndOfDayUIManager]::NightReactorFailure=$false
    $script:counts=@{close=0;sleep=0;bell=0;save=0;morning=0}
    [ModHelper]::TestData=[System.Collections.Generic.Dictionary[string,string]]::new();[EleanorRomance.RomanceState]::ResetForNewGame($false)
    $station.dayCounter=$day;$store.storeState=$state;$store.visitLeftTonight=1;$store.currentClientInstance=$null;$store.storeClientManager.clientStack.Clear();$store.playerCash=250
    Hook LoveA2Closing Reset;[EleanorRomance.EndingPageUI]::HideRoutePage();[EleanorRomance.EndingPageUI]::FailPage=$false;[MetaHelper]::NightTimer=$null
}
function Choose {
    Assert ([EleanorRomance.EndingPageUI]::NightPage) 'Expected a page before clicking.'
    $action=[EleanorRomance.EndingPageUI]::Next
    [EleanorRomance.EndingPageUI]::HideRoutePage(); if($action){$action.Invoke()}
}
function Reload { Hook LoveA2Closing Reset; [EleanorRomance.EndingPageUI]::HideRoutePage(); Hook LoveA2Closing OnLoaded; Hook MaidGalaClosing OnLoaded; Hook ChapterLoadedReportPatch OnLoaded }
function CrossNight {
    Assert ($counts.sleep -eq 1) 'Expected a single native sleep entry.'
    $beforeBlack.Invoke($blackInstance,@());$afterBlack.Invoke($blackInstance,@())
    Assert (($events -join '/') -eq 'night/events/day/save/morning') 'Native sleep callbacks lost or duplicated a checkpoint.'
    $bed.OnEndDayButtonClick(); Assert ($counts.sleep -eq 1) 'Sleep restarted from morning.'
}
function Love { [EleanorRomance.LoveState]::Start(54) }
function Dual { [EleanorRomance.RomanceState]::Route=1;[EleanorRomance.RomanceState]::MotherState=1;[EleanorRomance.DualState]::Accept();[EleanorRomance.DualState]::Relation=2 }
function Maid { [EleanorRomance.MaidState]::FeatureVersion=2;[EleanorRomance.MaidState]::EntryKind=3;[EleanorRomance.MaidState]::Contract=1;[EleanorRomance.MaidV2State]::CoWork=$true }
function Mark([string]$id){ [ModHelper]::GetModDataInt('eleanor_romance',"er.cg.$id",-1) }
function FinishWindow([bool]$expectMonologueAfter = $false, [int]$choiceIndex = -1) {
    Assert (Hook ChapterVisits get_Talking) 'Expected dialogue at the window.'
    $ui = [DialogUIManager]::TestInstance
    $node = $ui.currentDialog
    Assert ($null -ne $node) 'Window dialogue did not start.'
    Assert ($ui.isSecMonologuePlaying) 'WindowTalk failed to enable monologue mode for null-client dialogue.'
    $steps = 0
    while ($node) {
        $steps++
        Assert ($steps -lt 60) 'Window dialogue loop exceeded expected length.'
        if ($node.plainText -cmatch '^er_cgchap_love_night_book_post_(\d+)$') {
            $line = [int]$Matches[1]
            $frame = if ($line -lt 14) { 'er_event_love_book_cg' } else { 'er_event_love_book_cg_2' }
            Assert ((Hook CgStageBackdrop get_CurrentCgKey) -ceq $frame) "Wrong book backdrop at line $line"
            Assert ((!$node.nextDialogue) -eq ($line -eq 24)) "Wrong last book line at $line"
        }
        if ($node.plainText -cmatch '^er_cgchap_rev_ride_post_(\d+)$') {
            $line = [int]$Matches[1]
            $frame = if ($line -lt 2) { 'er_event_revolution_ride_cg' } else { 'er_event_revolution_ride_cg_2' }
            Assert ((Hook CgStageBackdrop get_CurrentCgKey) -ceq $frame) "Wrong rev_ride backdrop at line $line"
            Assert ((!$node.nextDialogue) -eq ($line -eq 26)) "Wrong last rev_ride line at $line"
        }
        if ($node.choices.Count -gt 0) {
            Assert ($choiceIndex -ge 0 -and $choiceIndex -lt $node.choices.Count) "Unexpected choice in linear CG dialogue (choices=$($node.choices.Count), choiceIndex=$choiceIndex)."
            $picked = $node.choices[$choiceIndex]
            if ($picked.Item3) { $picked.Item3.Invoke() }
            $replyNode = $picked.Item2
            Assert ($null -ne $replyNode) 'Choice reply node was null.'
            $ui.currentDialog = $replyNode
            if ($replyNode.startAction) { $replyNode.startAction.Invoke() }
            $node = $replyNode
            continue
        }
        if (!$node.nextDialogue) {
            $ui.EndConversation()
            $node.ExecuteEndAction()
            break
        }
        $expectedNext = $node.nextDialogue
        $ui.ContinueConversation()
        Assert ([object]::ReferenceEquals($ui.currentDialog, $expectedNext)) "Native ContinueConversation aborted at line $steps ('$($node.plainText)')."
        $node = $ui.currentDialog
    }
    Assert (!(Hook ChapterVisits get_Talking)) 'WindowTalk stayed locked after reaching the final line.'
    Assert ($ui.isSecMonologuePlaying -eq $expectMonologueAfter) 'WindowTalk left unexpected isSecMonologuePlaying state after finishing.'
}
function FinishCgStage([string]$id, [int]$choiceIndex = 0, [bool]$expectMonologueAfter = $false) {
    $stageType = $modTypes.GetType('EleanorRomance.CgStageBackdrop')
    $artDict = $modTypes.GetType('EleanorRomance.ChapterVisits').GetField('Art',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null)
    $expectedKey = $artDict[$id]
    $historyList = $stageType.GetField('ShownCgHistory',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null)
    $startHistCount = [Math]::Max(0, $historyList.Count - 1)
    Assert ($stageType.GetProperty('Active',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null)) "$id did not launch CgStageBackdrop after still."
    Assert (!(Hook CgStageBackdrop get_BubblesHidden)) "$id entered with dialogue hidden."
    $firstLine = [DialogUIManager]::TestInstance.currentDialog
    Assert ($null -ne $firstLine -and $firstLine.plainText) "$id is missing its opening dialogue."
    Hook CgStageBackdrop SetBubblesHidden @($true)
    Assert (Hook CgStageBackdrop get_BubblesHidden) "$id could not hide dialogue."
    Hook CgStageBackdrop OnBackdropClicked
    Assert (!(Hook CgStageBackdrop get_BubblesHidden)) "$id backdrop click did not reveal dialogue."
    Hook CgStageBackdrop SetBubblesHidden @($true)
    Assert (!(Hook ChapterStageAdvancePatch Prefix)) "$id advanced while text was hidden."
    Assert ((Hook ChapterStageAdvancePatch Prefix) -and !(Hook CgStageBackdrop get_BubblesHidden)) "$id advance did not restore normal input."
    Assert ([object]::ReferenceEquals($firstLine,[DialogUIManager]::TestInstance.currentDialog)) "$id lost its first line during restore."
    Assert ($stageType.GetProperty('CurrentCgKey',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null) -ceq $expectedKey) "$id showed wrong CG backdrop key."
    Assert (Hook ChapterVisits get_Talking) "$id CgStageBackdrop did not hold Talking guard."
    Assert (!(Hook ChapterWindowDoorPatch Prefix) -and !(Hook ChapterWindowBedrollPatch Prefix) -and !(Hook ChapterWindowMapPatch Prefix)) "$id CgStageBackdrop left door/bedroll/map unlocked."
    $allowedChoice = if ($id -ceq 'love_night_bathhouse') { $choiceIndex } else { -1 }
    FinishWindow $expectMonologueAfter $allowedChoice
    Assert (!$stageType.GetProperty('Active',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null)) "CgStageBackdrop stayed open after $id PostCg finished."
    $expectedCg2 = @{
        'love_night_book' = 'er_event_love_book_cg_2'
        'love_night_supper' = 'er_event_love_supper_cg_2'
        'love_night_stay' = 'er_event_love_wakeup_cg_2'
        'love_night_bathhouse' = $(if ($choiceIndex -eq 0) { 'er_event_love_bathhouse_cg_2' } else { 'er_event_love_bathhouse_cg_3' })
        'maid_night_steps' = 'er_event_maid_steps_cg_3'
        'maid_night_costume' = 'er_event_maid_costume_cg'
        'maid_night_encore' = 'er_event_maid_encore_cg_2'
        'dual_night_bath' = 'er_event_harem_bath_cg_2'
        'dual_night_fireworks' = 'er_event_harem_fireworks_cg'
        'dual_night_hotel' = 'er_event_harem_hotel_cg_2'
        'rev_ride' = 'er_event_revolution_ride_cg_2'
        'rev_night_departure' = 'er_event_revolution_departure_cg_2'
        'rev_night_jacket' = 'er_event_revolution_jacket_cg_2'
        'rev_night_barracks' = 'er_event_revolution_barracks_cg_2'
    }
    if ($expectedCg2.ContainsKey($id)) {
        $seen = @()
        for ($hi = $startHistCount; $hi -lt $historyList.Count; $hi++) { $seen += $historyList[$hi] }
        Assert ($seen -contains $expectedKey -and $seen -contains $expectedCg2[$id]) "$id did not swap from $expectedKey to $($expectedCg2[$id]) (seen: $($seen -join ', '))."
        if ($id -ceq 'love_night_book') {
            Assert (($seen -join '|') -ceq 'er_event_love_book_cg|er_event_love_book_cg_2') "Incorrect book CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'love_night_supper') {
            $frames = @('er_event_love_supper_cg','er_event_love_supper_cg_2','er_event_love_supper_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect supper CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'love_night_stay') {
            $frames = @('er_event_love_wakeup_cg','er_event_love_wakeup_cg_2','er_event_love_wakeup_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect stay CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'love_night_bathhouse') {
            $frames = if ($choiceIndex -eq 0) { @('er_event_love_bathhouse_cg','er_event_love_bathhouse_cg_2') } else { @('er_event_love_bathhouse_cg','er_event_love_bathhouse_cg_3') }
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect bathhouse branch $choiceIndex CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id choice $choiceIndex displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'maid_night_steps') {
            $frames = @('er_event_maid_steps_cg_2','er_event_maid_steps_cg_3','er_event_maid_steps_cg_4')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect steps CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'maid_night_encore') {
            $frames = @('er_event_maid_encore_cg','er_event_maid_encore_cg_2','er_event_maid_encore_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect encore CG sequence"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'maid_night_costume') {
            $frames = @('er_event_maid_costume_cg_2','er_event_maid_costume_cg_3','er_event_maid_costume_cg')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect costume CG sequence"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'dual_night_bath') {
            $frames = @('er_event_harem_bath_cg','er_event_harem_bath_cg_2','er_event_harem_bath_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect dual_night_bath CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'dual_night_fireworks') {
            $frames = @('er_event_harem_fireworks_cg_2','er_event_harem_fireworks_cg','er_event_harem_fireworks_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect dual_night_fireworks CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'dual_night_hotel') {
            $frames = @('er_event_harem_hotel_cg','er_event_harem_hotel_cg_2','er_event_harem_hotel_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect dual_night_hotel CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'rev_ride') {
            Assert (($seen -join '|') -ceq 'er_event_revolution_ride_cg|er_event_revolution_ride_cg_2') "Incorrect rev_ride CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'rev_night_departure') {
            $frames = @('er_event_revolution_departure_cg','er_event_revolution_departure_cg_2','er_event_revolution_departure_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect rev_night_departure CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'rev_night_jacket') {
            $frames = @('er_event_revolution_jacket_cg','er_event_revolution_jacket_cg_2','er_event_revolution_jacket_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect rev_night_jacket CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
        if ($id -ceq 'rev_night_barracks') {
            $frames = @('er_event_revolution_barracks_cg','er_event_revolution_barracks_cg_2','er_event_revolution_barracks_cg_3')
            Assert (($seen -join '|') -ceq ($frames -join '|')) "Incorrect rev_night_barracks CG sequence (seen: $($seen -join '|'))"
            Write-Output "PASS $id linear displayed $($seen -join ' -> ')"
        }
    }
}
function FinishClosingWalkIn {
    $ui = [DialogUIManager]::TestInstance
    $node = $ui.currentDialog
    Assert ($null -ne $node) 'Closing customer dialogue did not start.'
    Assert ($null -ne $store.currentClientInstance) 'Closing scene did not arrive as a customer.'
    $steps = 0
    while ($node) {
        $steps++
        Assert ($steps -lt 50) 'Closing customer dialogue loop exceeded expected length.'
        Assert ($node.choices.Count -eq 0) 'Unexpected choice in the linear closing dialogue.'
        if (!$node.nextDialogue) {
            $ui.EndConversation()
            $node.ExecuteEndAction()
            break
        }
        $expectedNext = $node.nextDialogue
        $ui.ContinueConversation()
        Assert ([object]::ReferenceEquals($ui.currentDialog, $expectedNext)) "Native ContinueConversation aborted at line $steps ('$($node.plainText)')."
        $node = $ui.currentDialog
    }
}
foreach ($early in @($false, $true)) {
    Fresh 4
    [EleanorRomance.RomanceState]::ResetForNewGame($early)
    $bed.OnEndDayButtonClick()
    CrossNight
    Assert ($station.dayCounter -eq 5 -and (Mark wake) -eq -1) 'A fresh fourth night scheduled a wake illustration.'
    Assert (!(Hook ChapterVisits get_Talking) -and (Hook ChapterOpenShutterPatch Prefix)) 'Fresh day 5 blocked the shutter.'
    [ModHelper]::TestData=$morningSave
    Reload
    Assert ((Hook ChapterOpenShutterPatch Prefix) -and (Hook ChapterWindowDoorPatch Prefix) -and (Hook ChapterWindowBedrollPatch Prefix) -and (Hook ChapterWindowMapPatch Prefix)) 'Reloading fresh day 5 locked an interaction.'
}
'PASS fresh day 5 and its morning autosave for ordinary and early starts.'

foreach ($case in 'wake only', 'stay without proposal', 'proposal with wrong stay date') {
    Fresh 5 MORNING
    [ModHelper]::SetModDataInt('eleanor_romance','er.cg.wake',5)
    if ($case -eq 'stay without proposal') {
        [ModHelper]::SetModDataInt('eleanor_romance','er.cg.love_night_stay',4)
    }
    if ($case -eq 'proposal with wrong stay date') {
        Love
        [EleanorRomance.LoveState]::A3T2Done=$true
        [ModHelper]::SetModDataInt('eleanor_romance','er.cg.love_night_stay',3)
    }
    Reload
    Assert (Hook ChapterOpenShutterPatch Prefix) "Invalid wake CG blocked opening on day 5 ($case)."
    Assert ((Mark wake) -eq -1) "Invalid wake CG was still scheduled ($case)."
    foreach ($guard in 'ChapterWindowDoorPatch','ChapterWindowBedrollPatch','ChapterWindowMapPatch') {
        Assert (Hook $guard Prefix) "Interaction stayed locked after skipping the CG ($case, $guard)."
    }
}
'PASS day 5 skips an unearned wake CG and releases the shutter, door, bedroll and map.'

Fresh 65;Love;[EleanorRomance.LoveState]::Act1Done=$true;[EleanorRomance.LoveState]::A3T2Done=$true;[EleanorRomance.LoveState]::Complete(9)
$bed.OnEndDayButtonClick();$bed.OnEndDayButtonClick();Assert ($counts.sleep -eq 0) 'Sleep leaked through the window dialogue.'
Assert ([DialogUIManager]::TestInstance.currentDialog.title -ceq 'er_name_narrator') 'The stayover night must begin behind the closed shutter.'
Reload;$bed.OnEndDayButtonClick();FinishWindow
Assert ((Mark love_night_stay) -eq 65 -and (Mark love_night_supper) -eq -1 -and (Mark wake) -eq 66) 'Wrong wake checkpoint.'
$bed.OnEndDayButtonClick();CrossNight;Choose
Assert ((Mark wake) -eq 66 -and !(Hook ChapterOpenShutterPatch Prefix)) 'Morning wake CG theatre did not guard shutter before PostCg.'
FinishCgStage 'love_night_stay' 0
Assert ((Mark wake) -eq -1) 'Wake not consumed'
[ModHelper]::TestData=$morningSave;Reload;Assert (!(Hook ChapterOpenShutterPatch Prefix)) 'Reload missed morning picture';Choose
Assert (!(Hook ChapterOpenShutterPatch Prefix)) 'Reload morning PostCg did not guard shutter.'
FinishCgStage 'love_night_stay' 1
Assert (Hook ChapterOpenShutterPatch Prefix) 'Morning opening blocked.'
'PASS automatic proposal night, window reload, next-morning illustration + CG stage theatre (both choices) and single native autosave.'
foreach($failArt in @($false,$true)) {
    Fresh 51 OPEN;Maid;[EleanorRomance.MaidState]::Progress=19;[EleanorRomance.MaidV2State]::Act2Done=$true
    $shutter.EndAndClose()
    Assert ($counts.close -eq 0 -and $counts.bell -eq 1 -and $null -ne $store.currentClientInstance) 'Trial performance did not arrive as a customer.'
    $shutter.EndAndClose();$bed.OnEndDayButtonClick()
    Assert ($counts.close -eq 0 -and $counts.sleep -eq 0) 'Trial performance closed too early.'
    Assert (!(Hook ChapterWindowDoorPatch Prefix) -and !(Hook ChapterWindowBedrollPatch Prefix) -and !(Hook ChapterWindowMapPatch Prefix)) 'Closing customer left interactions unlocked.'
    [EleanorRomance.EndingPageUI]::FailPage=$failArt;FinishClosingWalkIn;if(!$failArt){Choose}
    FinishCgStage 'maid_stage_soundcheck'
    Assert ((Mark maid_stage_soundcheck) -ge 0 -and $counts.close -eq 1 -and $store.visitLeftTonight -eq 1 -and $counts.sleep -eq 0) 'Trial performance took the evening.'
    Assert ((Hook ChapterWindowDoorPatch Prefix) -and (Hook ChapterWindowBedrollPatch Prefix) -and (Hook ChapterWindowMapPatch Prefix)) 'Closing customer kept interactions locked.'
    $store.currentClientInstance=$null
    $bed.OnEndDayButtonClick();CrossNight
}
'PASS trial performance and unavailable picture resume the shutter once.'
foreach($loaded in @('none','OPEN','CLOSED','stale')) {
    Fresh 57 OPEN;Love; Hook LoveA2Closing FinishFromVisit
    if($loaded -eq 'OPEN'){Reload}else{Choose}
    $old=[MetaHelper]::NightTimer;Assert ($null -ne $old) 'Missing meal sleep timer.'
    if($loaded -eq 'CLOSED'){Reload;Assert (!(Hook ChapterLoadedReportPatch Prefix)) 'Old morning report advanced the evening';$old.Invoke();Assert ($counts.sleep -eq 0) 'Old timer survived reload';$old=[MetaHelper]::NightTimer}
    if($loaded -eq 'stale'){Fresh 57 CLOSED;$old.Invoke();Assert ($counts.sleep -eq 0) 'Old slot timer advanced a different slot';continue}
    if($loaded -eq 'none'){$old.Invoke()}else{$bed.OnEndDayButtonClick()};$old.Invoke();$bed.OnEndDayButtonClick()
    Assert ($counts.close -eq 1 -and $store.visitLeftTonight -eq 0) 'Meal closure count or outing incorrect'; CrossNight
}
'PASS Sophia forced close, OPEN/CLOSED recovery, manual sleep versus timer, stale timer after slot change.'
foreach($loaded in @('none','OPEN','CLOSED','stale')) {
    Fresh 61 OPEN;Maid;[EleanorRomance.RomanceState]::EpilogueDone=$true;[EleanorRomance.MaidState]::Progress=26;[EleanorRomance.MaidState]::ProgressDay=59
    $shutter.EndAndClose()
    Assert ($counts.close -eq 0 -and $counts.bell -eq 1 -and $null -ne $store.currentClientInstance -and $store.currentClientInstance.storeClient.identifier -eq 'er_story_v2_v2_a4c3') 'Gala visit did not intercept closing shutter.'
    Assert (!(Hook ChapterWindowDoorPatch Prefix) -and !(Hook ChapterWindowBedrollPatch Prefix) -and !(Hook ChapterWindowMapPatch Prefix)) 'Gala closing visit left interactions unlocked.'
    $ui = [DialogUIManager]::TestInstance; $node = $ui.currentDialog
    Assert ($store.currentClientInstance.storeClient.spriteName -ceq [EleanorRomance.PortraitCompat]::GalaKey) 'The gala gown must be visible as soon as Eleanor arrives.'
    Assert ($node.plainText -ceq 'er_maid_v2_v2_a4c3_reveal_01' -and $node.nextDialogue.plainText -ceq 'er_maid_v2_v2_a4c3_reveal_02') 'The gala reveal must precede the invitation dialogue.'
    while ($node) {
        if ($node.choices.Count) { $node = $node.choices[0].Item2 }
        elseif ($node.nextDialogue) { $node = $node.nextDialogue }
        else { $node.ExecuteEndAction(); break }
    }
    Assert ([EleanorRomance.MaidV2State]::GalaInvited -and [EleanorRomance.MaidState]::Progress -eq 27 -and [EleanorRomance.EndingPageUI]::Text -eq 'er_story_cg_gala_text') 'Gala visit did not open gala CG.'
    if($loaded -eq 'OPEN'){Reload}else{Choose}
    $old=[MetaHelper]::NightTimer;Assert ($null -ne $old) 'Missing gala sleep timer.'
    if($loaded -eq 'CLOSED'){Reload;Assert (!(Hook ChapterLoadedReportPatch Prefix)) 'Old morning report advanced gala evening';$old.Invoke();Assert ($counts.sleep -eq 0) 'Old gala timer survived reload';$old=[MetaHelper]::NightTimer}
    if($loaded -eq 'stale'){Fresh 61 CLOSED;$old.Invoke();Assert ($counts.sleep -eq 0) 'Old gala slot timer advanced a different slot';continue}
    if($loaded -eq 'none'){$old.Invoke()}else{$bed.OnEndDayButtonClick()};$old.Invoke();$bed.OnEndDayButtonClick()
    Assert ($counts.close -eq 1 -and $store.visitLeftTonight -eq 0 -and (Mark maid_night_encore) -eq -1) 'Gala night closure count, outing or encore guard incorrect'; CrossNight
}
'PASS Maid gala closing-shutter interception, gala CG, skipped evening, OPEN/CLOSED recovery and encore separation.'
Fresh 66 OPEN;Dual;Hook DualClosingDay Finish;Hook DualClosingDay Finish;Hook DualClosingDay OnLoaded
Assert ($counts.close -eq 1 -and $counts.sleep -eq 0 -and $store.visitLeftTonight -eq 1 -and $store.playerCash -eq 2250) 'Paid closure lost the outing or duplicated payment.'
Choose;$bed.OnEndDayButtonClick();CrossNight
'PASS paid closure awards 2000 once and leaves one outing until the player sleeps.'
foreach($outing in @($false,$true)) {
    Fresh 73;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67);$store.healthData.wentToAfterhoursLastNight=$outing
    [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_bath',69)
    [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_pool',70)
    [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_fireworks',71)
    [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_hotel',72)
    $bed.OnEndDayButtonClick()
    $line = [DialogUIManager]::TestInstance.currentDialog
    Assert ($line.title -ceq 'PLAYER' -and $line.plainText -ceq 'er_cg_shop_sign') 'The shopkeeper should remember the sign before supper.'
    FinishWindow;Reload;$bed.OnEndDayButtonClick();Assert ([EleanorRomance.EndingPageUI]::Text -eq 'er_cg_shop_caption') 'E4 card did not resume';Choose;$bed.OnEndDayButtonClick();CrossNight
}
# An unseen Harem bedtime CG on D+6 must play before dual_final_shop locks it out.
Fresh 73;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
[ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_bath',69)
[ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_pool',70)
[ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_fireworks',71)
$bed.OnEndDayButtonClick()
$line = [DialogUIManager]::TestInstance.currentDialog
Assert ($line.plainText -ceq 'er_cgchap_dual_night_hotel_bedtime') 'dual_final_shop preempted unseen dual_night_hotel on D+6.'
FinishWindow;Choose;FinishCgStage 'dual_night_hotel' 0;CrossNight
foreach($oldIntro in @($false,$true)) {
    Fresh 75 MORNING;[EleanorRomance.RomanceState]::Route=3;[EleanorRomance.RomanceState]::MotherState=2;[EleanorRomance.RomanceState]::RevVersion=2;[EleanorRomance.RomanceState]::RevComplete=$true
    if($oldIntro){[ModHelper]::SetModDataBool('eleanor_romance','revv2.cg.knock_intro',$true)}
    Hook ChapterMorningPatch Postfix;Assert (!(Hook ChapterOpenShutterPatch Prefix)) 'E9 missed shutter';if(!$oldIntro){FinishWindow};Reload
    Assert (!(Hook ChapterOpenShutterPatch Prefix)) 'E9 lost card';Assert ([EleanorRomance.EndingPageUI]::Text -eq 'er_cg_knock_caption') 'E9 added caption text';Choose
    Assert (Hook ChapterOpenShutterPatch Prefix) 'E9 blocked opening';Assert ([EleanorRomance.RomanceState]::RevEndingShown) 'E9 not committed'
}
'PASS both E4 arrivals, E9 mid-finale loads, released intro checkpoint.'
Fresh 61;[EndOfDayUIManager]::NightReactorFailure=$true;$bed.OnEndDayButtonClick();$beforeBlack.Invoke($blackInstance,@());$afterBlack.Invoke($blackInstance,@())
Assert (($events -join '/') -eq 'night/events/day/over') 'Game over saved or opened the next morning.'
'PASS native game-over fork ends before the save and morning report.'

function WalkIn([string]$name) {
    $client=[StoreClient]::new();$client.identifier=$name;$client.clientIntent='BUY';$client.dismissable=$true;return $client
}
function CaptureQueue([object[]]$walkins) {
    Hook ChapterTradeQueuePatch Prefix
    foreach($c in $walkins){Hook ChapterRandomWalkInPatch Postfix @($c)}
    Hook ChapterTradeQueuePatch Postfix @($store.storeClientManager)
}
foreach($late in @($false,$true)) {
    Fresh 62 OPEN;Love;[EleanorRomance.LoveState]::A3T1Done=$true;[EleanorRomance.LoveState]::NextVisitDay=63;[EleanorRomance.RomanceState]::Chapter=[EleanorRomance.RomanceState]::ChapterComplete
    $one=WalkIn 'base';$q=$store.storeClientManager.clientStack;$q.Add($one);CaptureQueue @($one);$store.TryCallNextClient()
    Assert ($counts.bell -eq 1 -and $counts.close -eq 0) 'CG intercepted an ordinary call.'
    $shutter.EndAndClose();FinishClosingWalkIn
    if($late){$external=WalkIn 'other_mod';$external.sourceModId='another_mod';$q.Add($external)}
    Choose
    FinishCgStage 'love_day_promenade' $(if($late){1}else{0})
    if($late){Assert ($counts.close -eq 0 -and $q.Contains($external)) 'Lost late guest.'}
    else{Assert ($counts.close -eq 1 -and $store.visitLeftTonight -eq 1 -and $counts.sleep -eq 0) 'Day off changed the night.'}
}
'PASS day off at voluntary closure + CG stage theatre (both choices), normal service bell, late special guest protected.'

foreach($n in 0,1,2) {
    Fresh 70 OPEN;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67);$q=$store.storeClientManager.clientStack
    $daily=[EleanorRomance.DualStory]::CreateScene('daily');$q.Add($daily);$walks=@()
    for($i=0;$i -lt $n;$i++){$w=WalkIn "native$i";$walks+=@($w);$q.Add($w)}
    CaptureQueue $walks;Assert ([object]::ReferenceEquals($q[0],$daily)) 'Daily actor displaced.'
    Assert (($q.identifier -contains 'er_story_cg_dual_trade_brooch') -eq ($n -eq 2)) 'Trade consumed a reserved slot or failed to use two ordinary slots.'
    if($n -eq 2){$brooch=$q[2];Hook ChapterTradeQueuePatch TryInsert @($store.storeClientManager);Assert ([object]::ReferenceEquals($q[2],$brooch)) 'Duplicate CG on repeated generation.'
        $null=$q.Remove($daily);Assert ($store.CanEndDay()) 'An optional CG customer disabled the native shutter.';[EleanorRomance.DualState]::PendingId='daily';[EleanorRomance.DualState]::PendingScene=101;[EleanorRomance.DualState]::NextSceneDay=70;[EleanorRomance.RomanceState]::LastQueuedDay=70
        [EleanorRomance.DualDirector]::RecoverPending($store.storeClientManager)
        Assert ([EleanorRomance.DualState]::PendingId -eq '' -and [EleanorRomance.RomanceState]::LastQueuedDay -ne 70) 'CG impersonated an outstanding daily visit.'
        Assert (!(Hook StoryDirector HasModClient @($store.storeClientManager,$false))) 'Scheduler still blocks a surviving CG.'
        for($j=1;$j -le 13;$j++){[EleanorRomance.DualState]::Complete(('dv{0:d2}' -f $j))};[EleanorRomance.DualState]::LastDailyDay=66
        [EleanorRomance.DualState]::Flag('cg.shop.finished',$true)
        [EleanorRomance.DualState]::SetInt('reward.claimed',3)
        Assert ([EleanorRomance.DualDirector]::TryQueue($store.storeClientManager,70)) 'Lost visit could not be requeued.'
        Assert ($q.Contains($brooch) -and [EleanorRomance.DualState]::PendingId -eq 'daily') 'Wrong restored visit.'
    }
}
Fresh 70 OPEN;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67);$q=$store.storeClientManager.clientStack;$ordinary=WalkIn 'regular';$protected=WalkIn 'required-buyer';$protected.dismissable=$false;$q.Add($ordinary);$q.Add($protected);CaptureQueue @($ordinary,$protected)
Assert ($q.Contains($protected) -and !$store.CanEndDay()) 'An obligatory buyer was converted to an optional CG.'
Fresh 49 OPEN;Maid;[EleanorRomance.MaidState]::Progress=18;$q=$store.storeClientManager.clientStack
$delivery=[EleanorRomance.MaidBusiness]::CreateEvent(910);$dividend=[EleanorRomance.MaidDividends]::CreateVisit();$q.Add($delivery);$q.Add($dividend);$w1=WalkIn 'walk1';$w2=WalkIn 'walk2';$q.Add($w1);$q.Add($w2);CaptureQueue @($w1,$w2)
Assert ($q.Contains($delivery) -and $q.Contains($dividend) -and $q[3].identifier -eq 'er_story_cg_maid_trade_shopkeeper') 'Maid business and trader cannot coexist.'
Fresh 57 OPEN;Love;$sophia=[EleanorRomance.LoveStory]::CreateVisit(4);$q=$store.storeClientManager.clientStack;$q.Add($sophia);$native=WalkIn 'ordinary';$q.Add($native);$late=WalkIn 'future';$q.Add($late);Hook ChapterServingOrderPatch Prefix @($store)
Assert ($q.Count -eq 3 -and [object]::ReferenceEquals($q[2],$sophia) -and [object]::ReferenceEquals($q[0],$native) -and [object]::ReferenceEquals($q[1],$late)) 'Sophia was not last after future customers.'
'PASS actual dual daily and brooch coexist, dropped daily restored, commission/dividend with CG, Sophia after future clients.'
Fresh 66 OPEN;Dual;$paidDate=[EleanorRomance.DualStory]::CreateScene('dv10');$q=$store.storeClientManager.clientStack;$q.Add($paidDate);$ordinary=WalkIn 'ordinary';$q.Add($ordinary);$q.Add($delivery)
Hook ChapterServingOrderPatch Prefix @($store);Assert ([object]::ReferenceEquals($q[0],$delivery)) 'Paid date erased a reserved delivery.';$q.RemoveAt(0);Hook ChapterServingOrderPatch Prefix @($store);Assert ([object]::ReferenceEquals($q[0],$paidDate)) 'Ordinary walk-in displaced the paid date.'
'PASS paid date yields to a reserved visit and keeps priority over walk-ins.'

# The offline fixture leaves native sprite keys unresolved.
$tradePortraits = @{
    love_trade_wall = [EleanorRomance.ModConstants]::EleanorIntimatePortrait
    love_trade_kiss = [EleanorRomance.ModConstants]::EleanorIntimatePortrait
    dual_trade_dice = [EleanorRomance.ModConstants]::EleanorPlainCasualPortrait
    dual_trade_brooch = [EleanorRomance.ModConstants]::EleanorBlackMeshPortrait
    maid_trade_shopkeeper = 'maleLower1'
    maid_trade_shutters = [EleanorRomance.PortraitCompat]::MaidKey
    rev_trade_sill = 'eleanor_rev'
    rev_trade_wrist = 'eleanor_rev'
}
$companions = @{ dual_trade_dice = '莉迪亚'; dual_trade_brooch = '莉迪亚'; maid_trade_shopkeeper = '埃莉诺' }
# After the customer leaves, the shopkeeper chapter promotes Eleanor from the
# backup slot to the main window portrait for its post-CG conversation.
$postLeadCompanions = @{ maid_trade_shopkeeper = '埃莉诺' }
function AssertTradeDialogue($node, [string[]]$expected, [string]$id, [string]$part, [bool]$promotedCompanion = $false) {
    foreach ($spoken in $expected) {
        $speaker, $text = $spoken.Split('　',2)
        Assert ($node -and $node.plainText -ceq $text -and $node.choices.Count -eq 0) "Incorrect trade dialogue in $id ($part)."
        if ($speaker -ceq $companions[$id]) {
            if ($promotedCompanion) {
                Assert ($node.title -ceq [EleanorRomance.L]::Eleanor) "Promoted companion did not use the main speaking slot in $id ($part)."
            } else {
                Assert ($node.title -ceq [DialogUIManager]::SEC) "Companion used the main speaking slot in $id ($part)."
            }
        }
        $last = $node; $node = $node.nextDialogue
    }
    Assert (!$node) "Extra trade dialogue in $id ($part)."
    return $last
}

foreach ($id in $tradePortraits.Keys) {
    foreach ($paid in @($true,$false)) {
        Fresh 60 OPEN
        $chapter = Hook ChapterVisits Find @($id)
        $client = Hook ChapterVisits Trade @($chapter)
        Assert ($client.spriteName -ceq $tradePortraits[$id]) "Incorrect portrait for $id."
        if (!$paid) {
            $client.spriteName = 'eleanor1'
            Assert (Hook ChapterVisits RestoreTradePortrait @($client)) "Saved portrait was not restored for $id."
            Assert ($client.spriteName -ceq $tradePortraits[$id]) "Saved $id client still uses its previous outfit."
        }
        $instance = Blank ([StoreClientInstance]); $instance.storeClient = $client
        $store.currentClientInstance = $instance
        $ui = [DialogUIManager]::TestInstance; $ui.currentDialog = $null
        $fieldFlags = [Reflection.BindingFlags]'Instance,NonPublic'
        $field = if ($paid) { 'Sold' } else { 'Unsold' }
        $branchExpected = $chapter.GetType().GetField($field,$fieldFlags).GetValue($chapter)
        $afterExpected = $chapter.GetType().GetField('AfterTrade',$fieldFlags).GetValue($chapter)
        $expected = if ($afterExpected -and $afterExpected.Length -gt 0) { @($branchExpected) + @($afterExpected) } else { $branchExpected }
        $intro = $chapter.GetType().GetField('Intro',$fieldFlags).GetValue($chapter)
        $null = AssertTradeDialogue $client.mainDialogue $intro $id 'Intro'
        if ($paid) {
            $item = [DirectoryMaster]::Item('scrap_metal',$true)
            if ($client.clientIntent -eq [StoreClient+ClientIntent]::SELL) {
                $client.onItemSold.Invoke($item,100)
                [StoreClientInstance]::TestHasStock=$false
            } else {
                $client.onItemBought.Invoke($item,100)
                $client.clientBudget=0
            }
            $client.TestOnDealAccepted($null)
        } else { $store.TryPlayerDismissCurrentClient($true) }
        $last = AssertTradeDialogue $ui.currentDialog $expected $id $field
        Assert (![EleanorRomance.EndingPageUI]::NightPage) "Premature picture in $id."
        $last.ExecuteEndAction()
        Assert ((Mark $id) -eq 60 -and (Mark trade) -eq 60 -and [EleanorRomance.EndingPageUI]::NightPage) "Trade outcome (paid=$paid) did not show and record CG for $id."
        Assert ([EleanorRomance.EndingPageUI]::Text -ceq $chapter.GetType().GetField('Caption',$fieldFlags).GetValue($chapter)) "Incorrect caption for $id (paid=$paid)."
        $ui.currentDialog = $null
        Choose
        $postLines = $chapter.GetType().GetField('PostCg',$fieldFlags).GetValue($chapter)
        $postChoices = $chapter.GetType().GetField('PostChoices',$fieldFlags).GetValue($chapter)
        $postMerge = $chapter.GetType().GetField('PostMerge',$fieldFlags).GetValue($chapter)
        Assert ($null -ne $postLines -and $postLines.Length -gt 0) "Missing PostCg lines for $id."
        Assert ($null -ne $ui.currentDialog) "PostCg dialogue did not start after closing CG in $id (paid=$paid)."
        if ($postChoices -and $postChoices.Length -gt 0) {
            $promptNode = $ui.currentDialog
            foreach ($spoken in $postLines) {
                $speaker, $text = $spoken.Split('　',2)
                Assert ($promptNode -and $promptNode.plainText -ceq $text) "Incorrect PostCg lead in $id."
                if ($promptNode.nextDialogue) { $promptNode = $promptNode.nextDialogue }
            }
            Assert ($promptNode.choices.Count -eq $postChoices.Length) "Incorrect PostCg choice count in $id."
            for ($ci = 0; $ci -lt $postChoices.Length; $ci++) {
                $opt = $postChoices[$ci]
                $optLabel = $opt.GetType().GetField('Label',$fieldFlags).GetValue($opt)
                $optReply = $opt.GetType().GetField('Reply',$fieldFlags).GetValue($opt)
                $replyNode = $promptNode.choices[$ci].Item2
                Assert ($replyNode.plainText -ceq $optLabel) "Incorrect PostCg choice label $ci in $id."
                $cur = $replyNode.nextDialogue
                foreach ($spoken in $optReply) {
                    $speaker, $text = $spoken.Split('　',2)
                    Assert ($cur -and $cur.plainText -ceq $text) "Incorrect PostCg branch $ci in $id."
                    if ($speaker -ceq $companions[$id]) {
                        $expectedTitle = if ($postLeadCompanions.ContainsKey($id)) { [EleanorRomance.L]::Eleanor } else { [DialogUIManager]::SEC }
                        Assert ($cur.title -ceq $expectedTitle) "Companion lost its speaking slot in $id PostCg branch $ci."
                    }
                    $cur = $cur.nextDialogue
                }
                foreach ($spoken in $postMerge) {
                    $speaker, $text = $spoken.Split('　',2)
                    Assert ($cur -and $cur.plainText -ceq $text) "Incorrect PostCg merge in $id."
                    $lastPost = $cur; $cur = $cur.nextDialogue
                }
                Assert (!$cur) "Extra PostCg lines in $id branch $ci."
            }
            $lastPost.ExecuteEndAction()
        } else {
            $lastPost = AssertTradeDialogue $ui.currentDialog $postLines $id 'PostCg' $postLeadCompanions.ContainsKey($id)
            $lastPost.ExecuteEndAction()
        }
    }
}
'PASS eight CG transaction portraits, companion dialogue, PostCg counter follow-ups, saved outfit restoration and 16 sale/no-sale outcomes.'

$earlyCasual = [EleanorRomance.PortraitCompat]::DefaultEleanorKey
$plainCasual = [EleanorRomance.ModConstants]::EleanorPlainCasualPortrait
$legacyCasualKeys = @('eleanor1', $earlyCasual, ($earlyCasual + '_female'))
foreach ($key in $legacyCasualKeys) {
    foreach ($id in @('er_story_ch1', 'er_story_ch2', 'er_story_dual_daily_3', 'other_mod_eleanor')) {
        $client = Blank ([StoreClient])
        $client.identifier = $id
        $client.displayName = 'Eleanor'
        $client.spriteName = $key
        Hook PortraitCompat SanitizeClient @($client)
        $expected = if ($id -eq 'er_story_dual_daily_3') { $plainCasual } else { $key }
        Assert ($client.spriteName -ceq $expected) "Incorrect saved casual portrait for $id ($key)."
    }
}
Assert ((Hook PortraitExpression BaseKey @($earlyCasual)) -ceq 'eleanor1') 'Early casual lost its expression family.'
Assert ((Hook PortraitExpression BaseKey @($plainCasual)) -ceq 'eleanor1_no_earrings') 'Later casual fell back to the early expression family.'
foreach ($family in 'eleanor2','eleanor3') {
    foreach ($key in $family, "cp_portrait_$family", "cp_portrait_${family}_female") {
        Assert ((Hook PortraitExpression BaseKey @($key)) -ceq $family) "Wrong expression base for $key."
    }
}
'PASS casual expression families, legacy saves, and another mod portrait.'

# The generated CG cue keys use one-based, two-digit line numbers.
$intro = [string[]]@('旁白　test','埃莉诺　test')
$head = Hook ChapterVisits DialogueFor @('rev_night_departure','intro',$intro,$null)
$tagArgs = @($head.nextDialogue,$null,$null)
Assert ((Hook PortraitExpression TryGetTag $tagArgs) -and $tagArgs[1] -ceq 'soft') 'Missing er_cg_rev_night_departure_intro_02.'
$secPatch = [EleanorRomance.ModEntry].Assembly.GetType('EleanorRomance.Patch_DisplaySecText')
Assert ($null -ne $secPatch -and $null -ne $secPatch.GetMethod('Prefix',[Reflection.BindingFlags]'Static,NonPublic')) 'Missing DisplaySecText expression patch for companion Eleanor scenes.'
$dv01 = [EleanorRomance.DualStory]::CreateScene('dv01')
$dv01Node = $dv01.mainDialogue
$secExprCount = 0
while ($dv01Node) {
    if ($dv01Node.title -ceq [DialogUIManager]::SEC) {
        $tArgs = @($dv01Node,$null,$null)
        if ((Hook PortraitExpression TryGetTag $tArgs) -and $tArgs[1]) { $secExprCount++ }
    }
    $dv01Node = $dv01Node.nextDialogue
}
Assert ($secExprCount -ge 4) "Companion SEC Eleanor lines in dv01 lost expression tags ($secExprCount)."
'PASS chapter expression cue on dialogue line 02 and DisplaySecText companion expression hook.'

$visits=@{
    'love_night_book'=54;'love_night_supper'=61;'love_night_bathhouse'=67;
    'dual_night_bath'=69;'dual_night_pool'=70;'dual_night_fireworks'=71;'dual_night_hotel'=72;
    'maid_night_steps'=55;'maid_night_costume'=58;'maid_night_encore'=61;
    'rev_ride'=58;'rev_night_departure'=62;'rev_night_jacket'=73;'rev_night_barracks'=74
}
foreach($id in $visits.Keys){
    $chapter=Hook ChapterVisits Find @($id)
        Fresh $visits[$id];$store.visitLeftTonight=0;$store.healthData.wentToAfterhoursLastNight=$true
        switch ($id) {
            'love_night_book' { Love;[EleanorRomance.LoveState]::T1Done=$true }
            'love_night_supper' { Love;[EleanorRomance.LoveState]::Act2Done=$true }
            'love_night_bathhouse' { Love;[EleanorRomance.LoveState]::A3T3Done=$true;[EleanorRomance.LoveState]::LastImportantDay=65 }
            'dual_night_bath' { Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67) }
            'dual_night_pool' {
                Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_bath',69)
            }
            'dual_night_fireworks' {
                Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_bath',69)
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_pool',70)
            }
            'dual_night_hotel' {
                Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_bath',69)
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_pool',70)
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_fireworks',71)
            }
            'maid_night_steps' { Maid;[EleanorRomance.MaidState]::Progress=24;[EleanorRomance.MaidV2State]::Act2Done=$true;[EleanorRomance.MaidV2State]::Act3Done=$true }
            'maid_night_costume' {
                Maid;[EleanorRomance.MaidState]::Progress=26;[EleanorRomance.MaidState]::ProgressDay=57;[EleanorRomance.MaidV2State]::Act2Done=$true;[EleanorRomance.MaidV2State]::Act3Done=$true
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.maid_night_steps',55)
            }
            'maid_night_encore' {
                Maid;[EleanorRomance.MaidState]::Progress=27;[EleanorRomance.MaidState]::ProgressDay=60;[EleanorRomance.MaidV2State]::Act2Done=$true;[EleanorRomance.MaidV2State]::Act3Done=$true;[EleanorRomance.MaidV2State]::GalaInvited=$true
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.maid_night_steps',55)
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.maid_night_costume',58)
            }
            'rev_ride' {
                [EleanorRomance.RomanceState]::MotherState=2;[EleanorRomance.RomanceState]::Route=3;[EleanorRomance.RomanceState]::RevVersion=2
                [EleanorRomance.RevolutionV2State]::Progress=284;[EleanorRomance.RevolutionV2State]::ProgressDay=57
            }
            'rev_night_departure' {
                [EleanorRomance.RomanceState]::MotherState=2;[EleanorRomance.RomanceState]::Route=3;[EleanorRomance.RomanceState]::RevVersion=2
                [EleanorRomance.RevolutionV2State]::Progress=286
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.rev_ride',58)
            }
            'rev_night_jacket' {
                [EleanorRomance.RomanceState]::MotherState=2;[EleanorRomance.RomanceState]::Route=3;[EleanorRomance.RomanceState]::RevVersion=2
                [EleanorRomance.RevolutionV2State]::Progress=286;[EleanorRomance.RomanceState]::RevComplete=$true
            }
            'rev_night_barracks' {
                [EleanorRomance.RomanceState]::MotherState=2;[EleanorRomance.RomanceState]::Route=3;[EleanorRomance.RomanceState]::RevVersion=2
                [EleanorRomance.RevolutionV2State]::Progress=286;[EleanorRomance.RomanceState]::RevComplete=$true
                [ModHelper]::SetModDataInt('eleanor_romance','er.cg.rev_night_jacket',73)
            }
        }
        $bed.OnEndDayButtonClick()
        $cue = [DialogUIManager]::TestInstance.currentDialog
        $expected = $chapter.GetType().GetField('BedtimeCue',[Reflection.BindingFlags]'Instance,NonPublic').GetValue($chapter)
        $expectedTitle = if ($id -in 'maid_night_steps','rev_night_departure') { 'PLAYER' } else { 'er_name_narrator' }
        Assert ($cue.title -ceq $expectedTitle -and $cue.plainText -ceq $expected.Split('　',2)[1]) "Wrong bedtime opening for $id."
        Assert (!$cue.startAction -and $cue.nextDialogue.startAction) "Portraits should be staged after the cue for $id."
        FinishWindow
        if($id -eq 'love_night_book'){Reload;$bed.OnEndDayButtonClick();FinishWindow}
        Assert ([EleanorRomance.EndingPageUI]::Text -ceq $chapter.GetType().GetField('Caption',[Reflection.BindingFlags]'Instance,NonPublic').GetValue($chapter)) "Extra CG text for $id."
        Choose
        FinishCgStage $id 0
        Assert ((Mark $id) -eq $visits[$id] -and $store.visitLeftTonight -eq 0 -and $store.healthData.wentToAfterhoursLastNight) "Wrong scene or changed outing result for $id."
        $bed.OnEndDayButtonClick();CrossNight
}
'PASS all 14 linear nights + pure-linear CG stage theatre (no branch-gated CGs), exact authored captions even without art, one save after each.'

# Verify 4-route pure-linear multi-CG playback and mid-dialogue `切图` directive.
foreach ($b2Case in @(
    @{ id='love_night_bathhouse'; day=67; route='love' },
    @{ id='maid_night_costume'; day=58; route='maid' },
    @{ id='maid_night_encore'; day=61; route='encore' },
    @{ id='dual_night_hotel'; day=72; route='dual' },
    @{ id='rev_night_barracks'; day=74; route='rev' }
)) {
    Fresh $b2Case.day;$store.visitLeftTonight=0
    switch ($b2Case.route) {
        'encore' {
            Maid;[EleanorRomance.MaidState]::Progress=27;[EleanorRomance.MaidState]::ProgressDay=60
            [EleanorRomance.MaidV2State]::Act2Done=$true;[EleanorRomance.MaidV2State]::Act3Done=$true;[EleanorRomance.MaidV2State]::GalaInvited=$true
            [ModHelper]::SetModDataInt('eleanor_romance','er.cg.maid_night_steps',55)
            [ModHelper]::SetModDataInt('eleanor_romance','er.cg.maid_night_costume',58)
        }
        'love' { Love;[EleanorRomance.LoveState]::A3T3Done=$true;[EleanorRomance.LoveState]::LastImportantDay=65 }
        'maid' { Maid;[EleanorRomance.MaidState]::Progress=27;[EleanorRomance.MaidV2State]::Act2Done=$true;[EleanorRomance.MaidV2State]::Act3Done=$true;[ModHelper]::SetModDataInt('eleanor_romance','er.cg.maid_night_steps',55) }
        'dual' {
            Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
            [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_bath',69)
            [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_pool',70)
            [ModHelper]::SetModDataInt('eleanor_romance','er.cg.dual_night_fireworks',71)
        }
        'rev'  { [EleanorRomance.RomanceState]::MotherState=2;[EleanorRomance.RomanceState]::Route=3;[EleanorRomance.RomanceState]::RevVersion=2;[EleanorRomance.RevolutionV2State]::Progress=286;[EleanorRomance.RomanceState]::RevComplete=$true;[ModHelper]::SetModDataInt('eleanor_romance','er.cg.rev_night_jacket',73) }
    }
    $bed.OnEndDayButtonClick();FinishWindow;Choose
    $pick = if ($b2Case.id -ceq 'love_night_bathhouse') { 1 } else { 0 }
    FinishCgStage $b2Case.id $pick
    Assert ((Mark $b2Case.id) -eq $b2Case.day) "$($b2Case.id) linear theatre did not complete."
}
$stageType = $modTypes.GetType('EleanorRomance.CgStageBackdrop')
$stageType.GetMethod('ResetHistory',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@())
$swapLines = [string[]]@('埃莉诺　第一段','切图　er_event_maid_encore_cg','埃莉诺　切图后')
$swapHead = Hook ChapterVisits DialogueFor @('maid_night_costume','post',$swapLines,$null)
[void]$stageType.GetMethod('Show',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@('er_event_maid_costume_cg',$null))
Assert ($stageType.GetProperty('CurrentCgKey',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null) -ceq 'er_event_maid_costume_cg') 'Initial CG backdrop key mismatch.'
Assert ($null -ne $swapHead.nextDialogue -and $null -ne $swapHead.nextDialogue.startAction) 'Multi-CG directive did not bind startAction to next node.'
$swapHead.nextDialogue.startAction.Invoke()
Assert ($stageType.GetProperty('CurrentCgKey',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null) -ceq 'er_event_maid_encore_cg') 'Multi-CG SwapCg did not update CurrentCgKey.'
Hook CgStageBackdrop SetBubblesHidden @($true)
$stageType.GetMethod('Hide',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@())
Assert (!(Hook CgStageBackdrop get_BubblesHidden) -and (Hook ChapterStageAdvancePatch Prefix)) 'Hidden state or input interception leaked out of CG stage.'
Assert (!$stageType.GetProperty('Active',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null)) 'CgStageBackdrop.Hide did not clear Active.'
'PASS 4-route choice branch 2 verification and mid-dialogue multi-CG swap (`切图`).'

# Regression for harem dual_night_bath deadlock: verify full multi-line advance through native
# ContinueConversation, door/bedroll/map blocking during talk & CG, and recovery on external abort.
Fresh 69;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
$bed.OnEndDayButtonClick()
$ui=[DialogUIManager]::TestInstance
Assert ((Hook ChapterVisits get_Talking) -and $ui.isSecMonologuePlaying) 'dual_night_bath did not enter monologue window talk.'
Assert ($ui.currentDialog.title -eq 'er_name_narrator' -and $ui.currentDialog.plainText -ceq 'er_cgchap_dual_night_bath_bedtime') 'dual_night_bath should begin with the knock.'
Assert (!(Hook ChapterWindowDoorPatch Prefix) -and !(Hook ChapterWindowBedrollPatch Prefix) -and !(Hook ChapterWindowMapPatch Prefix)) 'Door/bedroll/map stayed clickable during WindowTalk.'
# Simulate an unexpected clear of isSecMonologuePlaying before advancing: ContinueConversation prefix must restore it.
$ui.isSecMonologuePlaying=$false
$ui.ContinueConversation()
Assert ($ui.currentDialog.plainText -ceq 'er_cgchap_dual_night_bath_intro_01') 'dual_night_bath visitor line did not follow the knock.'
$ui.ContinueConversation()
Assert ($null -ne $ui.currentDialog -and $ui.currentDialog.plainText -ceq 'er_cgchap_dual_night_bath_intro_02') 'ContinueConversation dropped dual_night_bath after line 1.'
Assert ($ui.isSecMonologuePlaying) 'ContinueConversation prefix did not restore monologue mode.'
# Simulate an external abort (RemoveCurrentDialog): must unlock Talking & monologue so player can sleep or retry.
$ui.RemoveCurrentDialog()
Assert (!(Hook ChapterVisits get_Talking) -and !$ui.isSecMonologuePlaying) 'Aborted WindowTalk left Talking or monologue locked.'
Assert ((Hook ChapterWindowDoorPatch Prefix) -and (Hook ChapterWindowBedrollPatch Prefix) -and (Hook ChapterWindowMapPatch Prefix)) 'Controls stayed locked after WindowTalk abort.'
# Retry sleeping on the same night: dual_night_bath must play completely through window, CG, PostCg theatre, then sleep.
$bed.OnEndDayButtonClick()
FinishWindow
Assert (!(Hook ChapterWindowDoorPatch Prefix) -and !(Hook ChapterWindowBedrollPatch Prefix) -and !(Hook ChapterWindowMapPatch Prefix)) 'Door/bedroll/map stayed clickable while CG page was open.'
Choose
FinishCgStage 'dual_night_bath' 0
Assert ((Mark dual_night_bath) -eq 69 -and (Mark night) -eq 69) 'dual_night_bath did not record completion.'
$bed.OnEndDayButtonClick();CrossNight
# Preserve an already-active native security monologue if WindowTalk + StartCgStageTalk starts/resets alongside it.
Fresh 69;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
$ui.isSecMonologuePlaying=$true
$bed.OnEndDayButtonClick()
FinishWindow $true
Choose
FinishCgStage 'dual_night_bath' 1 $true
Assert ($ui.isSecMonologuePlaying) 'WindowTalk/StartCgStageTalk cleared a pre-existing native security monologue.'
$ui.isSecMonologuePlaying=$false
# Leaving the store mid-StartCgStageTalk must clear CgStageBackdrop and Talking cleanly.
Fresh 69;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
$bed.OnEndDayButtonClick();FinishWindow;Choose
Assert ($stageType.GetProperty('Active',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null)) 'Expected active CgStageBackdrop before leave-store cleanup check.'
Hook ChapterWindowLeaveStorePatch Prefix
Assert (!(Hook ChapterVisits get_Talking) -and !$ui.isSecMonologuePlaying -and !$stageType.GetProperty('Active',[Reflection.BindingFlags]'Static,NonPublic').GetValue($null)) 'Leave-store cleanup did not clear CgStageBackdrop/Talking state.'
# Premature EndConversation on a non-final line must clear WindowTalk so player can retry and sleep.
Fresh 69;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
$bed.OnEndDayButtonClick()
Assert ((Hook ChapterVisits get_Talking) -and $null -ne $ui.currentDialog.nextDialogue) 'Expected non-final WindowTalk line before premature EndConversation.'
$ui.EndConversation()
Assert (!(Hook ChapterVisits get_Talking) -and !$ui.isSecMonologuePlaying) 'Premature EndConversation left WindowTalk locked.'
$bed.OnEndDayButtonClick();FinishWindow;Choose;FinishCgStage 'dual_night_bath' 0;$bed.OnEndDayButtonClick();CrossNight
# Cross-mod sleep interception regression (Day 7 background prompt / post-closing bedtime mod):
# If another mod's OnEndDayButtonClick Prefix runs after ours and returns false, sleepStarting must NOT
# stay latched; the subsequent sleep attempt must still succeed.
Fresh 7
$script:otherBlocked = $true
$script:otherModSleepPrefix = { if ($script:otherBlocked) { $script:otherBlocked = $false; return $false }; return $true }
$bed.OnEndDayButtonClick()
Assert ($counts.sleep -eq 0) 'External mod sleep cancellation should have skipped native sleep.'
$bed.OnEndDayButtonClick()
Assert ($counts.sleep -eq 1) 'ChapterBedtimePatch latched sleepStarting after another mod cancelled OnEndDayButtonClick on Day 7.'
$bed.OnEndDayButtonClick()
Assert ($counts.sleep -eq 1) 'Duplicate sleep click during active blackscreen was not guarded.'
CrossNight
# Also verify cross-mod sleep interception chained right after an Eleanor bedtime CG + PostCg theatre.
Fresh 69;Dual;[EleanorRomance.DualState]::Complete('dv13');[EleanorRomance.DualState]::SetSceneDay('dv13',67)
$script:otherBlocked = $true
$script:otherModSleepPrefix = { if ($script:otherBlocked) { $script:otherBlocked = $false; return $false }; return $true }
$bed.OnEndDayButtonClick();FinishWindow;Choose;FinishCgStage 'dual_night_bath' 0
Assert ($counts.sleep -eq 0) 'External mod sleep cancellation after Eleanor bedtime CG should pause sleep once.'
$bed.OnEndDayButtonClick()
Assert ($counts.sleep -eq 1) 'Sleep stayed deadlocked after external mod cancelled post-CG sleep.'
CrossNight
# Morning check must clear sleepStarting even if BeginDay was skipped.
Fresh 10 CLOSED
$bed.OnEndDayButtonClick()
Assert ($counts.sleep -eq 1) 'Expected sleep entry before morning reset check.'
$store.storeState = 'MORNING'; Hook ChapterMorningPatch Postfix
$store.storeState = 'CLOSED'; $counts.sleep = 0
$bed.OnEndDayButtonClick()
Assert ($counts.sleep -eq 1) 'ChapterMorningPatch did not clear stale sleepStarting.'
'PASS dual_night_bath ContinueConversation advance, door/bedroll/map guards, abort/EndConversation/leave-store recovery, cross-mod sleep interception, and native monologue preservation.'

# Unified debug entry: ChapterVisits.DebugPlay(id) rebuilds the route state and starts
# any CG chapter through its normal trigger (bedtime, trade or closing walk-in).
$cgDebug = @{
    'love_night_book'='bedtime'; 'love_night_supper'='bedtime'; 'love_night_bathhouse'='bedtime';
    'love_night_stay'='stay'; 'dual_night_bath'='bedtime'; 'dual_night_pool'='bedtime'; 'dual_night_fireworks'='bedtime';
    'dual_night_hotel'='bedtime'; 'maid_night_steps'='bedtime'; 'maid_night_costume'='bedtime';
    'maid_night_encore'='bedtime'; 'rev_ride'='bedtime'; 'rev_night_departure'='bedtime';
    'rev_night_jacket'='bedtime'; 'rev_night_barracks'='bedtime';
    'love_trade_wall'='trade'; 'love_trade_kiss'='trade'; 'maid_trade_shopkeeper'='trade';
    'maid_trade_shutters'='trade'; 'dual_trade_dice'='trade'; 'dual_trade_brooch'='trade';
    'rev_trade_sill'='trade'; 'rev_trade_wrist'='trade';
    'love_day_promenade'='closing'; 'maid_stage_soundcheck'='closing'
}
Assert ($cgDebug.Count -eq 25) 'Expected 25 CG chapters in the debug entry check.'
foreach ($id in $cgDebug.Keys) {
    Fresh 60
    $msg = Hook ChapterVisits DebugPlay @($id)
    switch ($cgDebug[$id]) {
        'bedtime' {
            Assert ($msg -like '已启动 CG 章节*' -and (Hook ChapterVisits get_Talking)) "DebugPlay bedtime failed for $id ($msg)"
            Assert ((Hook ChapterVisits DebugPlay @($id)) -like '*请先结束当前*') "DebugPlay did not guard a running talk for $id."
            Hook ChapterVisits ResetWindow
        }
        'stay' {
            Assert ($msg -like '*唤醒页*' -and (Hook ChapterVisits get_Talking)) "DebugPlay stay failed ($msg)"
            FinishWindow
            Assert ((Mark love_night_stay) -eq 60 -and (Mark wake) -eq 61) 'DebugPlay stay did not schedule the next-morning wake page.'
        }
        'trade' {
            Assert ($msg -like '已排队 CG 章节*') "DebugPlay trade should queue while closed (${id}: $msg)"
            Assert (@($store.storeClientManager.clientStack | Where-Object { $_.identifier -ceq "er_story_cg_$id" }).Count -eq 1) "DebugPlay did not queue $id."
        }
        'closing' {
            Assert ($msg -like '*需要先开门营业*') "DebugPlay closing should require an open shop (${id}: $msg)"
        }
    }
}
# Full playback through DebugPlay: bathhouse (bedtime + two choices) and a closing walk-in.
Fresh 60
$msg = Hook ChapterVisits DebugPlay @('love_night_bathhouse')
Assert ($msg -like '已启动 CG 章节*' -and $msg -like '*love_night_bathhouse*') "DebugPlay bathhouse failed ($msg)"
FinishWindow;Choose
FinishCgStage 'love_night_bathhouse' 1
Assert ((Mark love_night_bathhouse) -eq 60 -and (Mark night) -eq 60) 'DebugPlay bathhouse did not complete.'
Fresh 60 OPEN
$msg = Hook ChapterVisits DebugPlay @('love_day_promenade')
Assert ($msg -like '已启动 CG 章节*' -and $msg -like '*love_day_promenade*') "DebugPlay closing failed ($msg)"
FinishClosingWalkIn;Choose
FinishCgStage 'love_day_promenade' 0
Assert ((Mark love_day_promenade) -eq 60) 'DebugPlay closing walk-in did not complete.'
'PASS DebugPlay starts all 25 CG chapters with rebuilt route state and completes bedtime and closing examples.'

# The caption page's Continue button persists on the CG stage and advances the same dialogue.
$hideToggle = Method $mod 'EleanorRomance.CgStageBackdrop' 'BuildHideToggle'
$toggleCalls = @($hideToggle.Body.Instructions | Where-Object { $_.Operand -is [Mono.Cecil.MethodReference] } | ForEach-Object { $_.Operand.Name })
Assert ($toggleCalls -contains 'BuildStoryContinue' -and $toggleCalls -contains 'OnBackdropClicked' -and $toggleCalls -contains 'AddListener') 'CG stage must keep the caption page Continue button wired to the dialogue advance.'
'PASS CG stage keeps the Continue button through the CG dialogue (assembly inspection).'
if($ReleasedSnapshots){
    $rows=Get-Content -LiteralPath $ReleasedSnapshots -Raw | ConvertFrom-Json -AsHashtable
    $checked=0
    foreach($row in $rows | Where-Object {$_.name -in 'E4-shown','E4-unshown','E9-shown','E9-unshown'}){
        $dualRoute=$row.name.StartsWith('E4');$state=if($dualRoute){'CLOSED'}else{'MORNING'}
        Fresh $row.day $state;[ModHelper]::TestData.Clear()
        foreach($key in $row.state.Keys){[ModHelper]::SetModData('eleanor_romance',$key,$row.state[$key])}
        [EleanorRomance.StoryDirector]::OnGameLoadedEarly();Hook LoveA2Closing OnLoaded;Hook ChapterLoadedReportPatch OnLoaded
        if($dualRoute){$bed.OnEndDayButtonClick()}else{$null=Hook ChapterOpenShutterPatch Prefix}
        if(Hook ChapterVisits get_Talking){FinishWindow}
        $pages=0;while([EleanorRomance.EndingPageUI]::NightPage -and $pages -lt 5){$pages++;Choose}
        $expected=if($row.name.EndsWith('-shown')){0}else{1}
        Assert ($pages -eq $expected) "Released $($row.name) replayed $pages pages instead of $expected."
        if($dualRoute){CrossNight}else{Assert (Hook ChapterOpenShutterPatch Prefix) 'Released E9 blocked opening.'}
        $checked++
    }
    Assert ($checked -eq 4) 'Missing released E4/E9 snapshots.'
    'PASS four released E4/E9 snapshots via load hooks, with completed and unseen endings.'
}

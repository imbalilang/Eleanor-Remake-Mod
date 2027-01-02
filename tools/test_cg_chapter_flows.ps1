# Read-only chapter regressions against the game's managed assembly, using the existing offline fixture.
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
$cgStation = Blank ([StoreStation]); [StoreStation]::TestInstance = $cgStation
$cgStore = Blank ([PlayerStore]); [PlayerStore]::TestInstance = $cgStore
$cgStore.storeClientData = [StoreClientData]::new()
$cgStore.storeClientManager = [StoreClientManager]::new()
$cgStore.startingPerks = [System.Collections.Generic.List[StartingPerk]]::new()
$cgStore.storeReputations = [System.Collections.Generic.List[StoreReputation]]::new()
$cgUI = Blank ([DialogUIManager]); [DialogUIManager]::TestInstance = $cgUI
$cgAssembly = [EleanorRomance.LoveState].Assembly
$eligible = $cgAssembly.GetType('EleanorRomance.ChapterVisits').GetMethod('Eligible',[Reflection.BindingFlags]'Static,NonPublic')
$due = $cgAssembly.GetType('EleanorRomance.ChapterFinales').GetMethod('Due',[Reflection.BindingFlags]'Static,NonPublic')
foreach ($early in @($false,$true)) {
    [EleanorRomance.RomanceState]::ResetForNewGame($early)
    $shift = if ($early) { 21 } else { 0 }
    $days = @(54,55,56,57,58,60,61,63,65,69)
    [EleanorRomance.LoveState]::Start($days[0]-$shift)
    for ($i=0; $i -lt $days.Length; $i++) {
        $cgStation.dayCounter = $days[$i]-$shift
        [EleanorRomance.LoveState]::Complete($i+1)
        if ($i+1 -lt $days.Length) {
            Assert ([EleanorRomance.LoveState]::NextVisitDay -eq $days[$i+1]-$shift) 'Next main visit blocks a planned CG.'
        }
        if ($i -eq 6) {
            $cgStation.dayCounter=62-$shift
            Assert ($eligible.Invoke($null,@('love_day_promenade'))) 'The approved day off is unreachable.'
        }
        if ($i -eq 8) {
            Assert ($eligible.Invoke($null,@('love_night_stay'))) 'Post-list stayover invitation is unreachable.'
            $cgStation.dayCounter++
            Assert (!$eligible.Invoke($null,@('love_night_stay'))) 'The invitation itself repeated on the following morning.'
        }
    }
    Assert ($due.Invoke($null,@([int](71-$shift),[int]4)) -eq 75-$shift) 'Fourth morning is mistimed.'
    Assert ($due.Invoke($null,@([int](67-$shift),[int]6)) -eq 73-$shift) 'Sixth evening is mistimed.'
}
# Delayed runs must keep story-phase CG chapters reachable; absolute date
# windows used to drop maid #3/#4 and the post-dv13 harem CG run.
[EleanorRomance.RomanceState]::ResetForNewGame($false)
$cgStation.dayCounter = 60
[EleanorRomance.RomanceState]::Route=1;[EleanorRomance.RomanceState]::MotherState=1
[EleanorRomance.MaidState]::FeatureVersion=2;[EleanorRomance.MaidState]::EntryKind=3;[EleanorRomance.MaidState]::Contract=1
[EleanorRomance.MaidV2State]::CoWork=$true;[EleanorRomance.MaidV2State]::Act2Done=$true
[EleanorRomance.MaidState]::Progress=19;[EleanorRomance.MaidState]::ProgressDay=50
Assert ($eligible.Invoke($null,@('maid_stage_soundcheck'))) 'Delayed Act 2 lost maid_stage_soundcheck.'
Assert ($eligible.Invoke($null,@('maid_trade_shopkeeper'))) 'Delayed Act 2 lost maid_trade_shopkeeper.'
Assert ($eligible.Invoke($null,@('maid_trade_shutters'))) 'Act 2->3 transition lost maid_trade_shutters.'
Assert (!$eligible.Invoke($null,@('maid_night_steps'))) 'maid_night_steps fired prematurely before Act3Done.'
[EleanorRomance.MaidV2State]::Act3Done=$true
Assert ($eligible.Invoke($null,@('maid_night_steps'))) 'Delayed Act 3 lost maid_night_steps.'

[EleanorRomance.RomanceState]::ResetForNewGame($false)
$cgStation.dayCounter = 67
[EleanorRomance.RomanceState]::Route=1;[EleanorRomance.RomanceState]::MotherState=1
[EleanorRomance.DualState]::Accept();[EleanorRomance.DualState]::Relation=2;[EleanorRomance.DualState]::Complete('dv13')
$cgStation.dayCounter = 75
Assert ($eligible.Invoke($null,@('dual_night_bath'))) 'Delayed harem route lost dual_night_bath.'
Assert ($eligible.Invoke($null,@('dual_trade_brooch'))) 'Delayed harem route lost dual_trade_brooch.'
Assert ($eligible.Invoke($null,@('dual_night_pool'))) 'Delayed harem route lost dual_night_pool.'
Assert ($eligible.Invoke($null,@('dual_night_fireworks'))) 'Delayed harem route lost dual_night_fireworks.'
Assert ($eligible.Invoke($null,@('dual_night_hotel'))) 'Delayed harem route lost dual_night_hotel.'

[EleanorRomance.RomanceState]::ResetForNewGame($false)
$cgStation.dayCounter = 80
[EleanorRomance.RomanceState]::Route=1;[EleanorRomance.RomanceState]::MotherState=1
[EleanorRomance.LoveState]::Start(54);[EleanorRomance.LoveState]::A2T2Done=$true
Assert ($eligible.Invoke($null,@('love_trade_wall'))) 'Delayed Act 2 lost love_trade_wall.'
[EleanorRomance.LoveState]::Act2Done=$true
Assert ($eligible.Invoke($null,@('love_night_supper'))) 'Delayed romance route lost love_night_supper.'
[ModHelper]::SetModDataInt('eleanor_romance','er.cg.love_night_supper',60)
Assert (!$eligible.Invoke($null,@('love_trade_wall'))) 'love_trade_wall leaked after love_night_supper.'
[EleanorRomance.LoveState]::A3T3Done=$true;[EleanorRomance.LoveState]::LastImportantDay=79
Assert (!$eligible.Invoke($null,@('love_night_bathhouse'))) 'love_night_bathhouse fired on same day as wake morning sex.'
[EleanorRomance.LoveState]::LastImportantDay=78
Assert ($eligible.Invoke($null,@('love_night_bathhouse'))) 'Delayed romance route lost love_night_bathhouse.'
[EleanorRomance.LoveState]::Act3Done=$true
Assert (!$eligible.Invoke($null,@('love_night_bathhouse'))) 'love_night_bathhouse leaked after the wedding.'
[EleanorRomance.LoveState]::Act3Done=$false;[EleanorRomance.LoveState]::A3T1Done=$true;[EleanorRomance.LoveState]::LastImportantDay=80;[EleanorRomance.LoveState]::NextVisitDay=81
Assert ($eligible.Invoke($null,@('love_day_promenade'))) 'Delayed romance route lost the A3T1 day off.'
$cgStation.dayCounter = 68;[EleanorRomance.LoveState]::Complete(9)
Assert ([EleanorRomance.LoveState]::NextVisitDay -eq 71) 'Late A3T3 did not leave two nights before the wedding.'

[EleanorRomance.RomanceState]::ResetForNewGame($false)
$cgStation.dayCounter = 80
[EleanorRomance.RomanceState]::Route=3;[EleanorRomance.RomanceState]::MotherState=2;[EleanorRomance.RomanceState]::RevVersion=2
[EleanorRomance.RevolutionV2State]::Progress=286;[EleanorRomance.RevolutionV2State]::ProgressDay=79
Assert ($eligible.Invoke($null,@('rev_trade_sill'))) 'Delayed revolution route lost rev_trade_sill.'
Assert ($eligible.Invoke($null,@('rev_ride'))) 'Delayed revolution route lost rev_ride.'
Assert ($eligible.Invoke($null,@('rev_trade_wrist'))) 'Delayed revolution route lost rev_trade_wrist.'
Assert ($eligible.Invoke($null,@('rev_night_departure'))) 'Delayed revolution route lost rev_night_departure.'
[EleanorRomance.RevolutionV2State]::ProgressDay=80
Assert (!$eligible.Invoke($null,@('rev_ride'))) 'rev_ride fired same night before next-day antiseptic trade.'
Assert ($due.Invoke($null,@([int]80,[int]6)) -eq 86) 'Late dual finale still clamps the post-route CG run.'
Assert ($due.Invoke($null,@([int]80,[int]4)) -eq 84) 'Late revolution finale still clamps the post-route CG run.'
# Inspect the actual Sofia transaction graph and its real no-sale wrap-up, up to the picture boundary.
[EleanorRomance.RomanceState]::ResetForNewGame($false)
$cgStation.dayCounter=57
[EleanorRomance.LoveState]::Start(54)
$client=[EleanorRomance.LoveStory]::CreateVisit(4)
$node=$client.mainDialogue
$mainKeys=@()
while($node){
    Assert ($node.choices.Count -eq 0) 'Linear Sophia visit should not interrupt with filler choices.'
    $mainKeys+=$node.plainText
    $node=$node.nextDialogue
}
Assert ($mainKeys -contains 'er_love_la2_s1_post_main_01') 'Sophia linear flow lost her mainline water-basin reply.'
$instance=Blank ([StoreClientInstance]); $instance.storeClient=$client; $cgStore.currentClientInstance=$instance
$cgStore.TryPlayerDismissCurrentClient($true)
$keys=@();$node=$cgUI.currentDialog
while($node){$keys+=$node.plainText;$node=$node.nextDialogue}
Assert ($keys -contains 'er_love_la2_t1_none_01') 'No-sale outcome must still lead to the escort.'
Assert ($keys[-2] -eq 'er_love_la2_s1_common_07' -and $keys[-1] -eq 'er_love_la2_s1_common_08') 'The escort is not the final beat before the stove CG.'
'PASS: Sophia choices and no-sale escort; both calendars, proposal gate, day off, and E4/E9 finale dates.'

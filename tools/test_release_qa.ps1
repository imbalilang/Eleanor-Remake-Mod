# Current rewrite: every authored choice path plus trade/cash/scheduler regressions.
[PlayerStore]::TestReleaseStock=[System.Collections.Generic.List[string]]::new()
# Register the game's item IDs as Unity's directory Awake would.
$directoryAwake=[ItemDirectory].BaseType.GetMethod('Awake',[Reflection.BindingFlags]'Instance,NonPublic')
foreach($type in @([MaterialDirectory],[ToolDirectory],[FoodItemDirectory],[AmenitiesItemDirectory],[ConstructionItemDirectory],[MeleeWeaponItemDirectory],[GunsItemDirectory])){
    $directoryAwake.Invoke((Blank $type),@())
}
$stockDraws=@{materialTable='nuts_metal';toolTable='welder';householdTable='shampoo';packedFoodTable='cup_noodle'}
[TableMaster]::TestStockDraw=[Func[string,string]]{param($table) $stockDraws[$table]}
function Reset-Modern($kind,$code){
    Reset-Run $(if($kind -eq 'dual'){20}else{$code})
    $station.dayCounter=80
    $store.playerCash=5000
    $store.storeState=[PlayerStore+StoreState]::CLOSED
    [EleanorRomance.MaidState]::FeatureVersion=2
    [EleanorRomance.RomanceState]::Route=2
    [EleanorRomance.RomanceState]::MotherState=1
    [EleanorRomance.RomanceState]::MotherVisited=$true
    [EleanorRomance.RomanceState]::Savings=500
    [EleanorRomance.RomanceState]::Romance=1
    [PlayerStore]::TestReleaseStock.Clear()
    if($kind -eq 'maid'){
        if($code -ge 12){[EleanorRomance.MaidV2State]::GapPaid=$true}
        if($code -ge 13){[EleanorRomance.MaidV2State]::Enter()}
        [EleanorRomance.MaidState]::Confession=1
    }
    if($kind -eq 'rev'){
        [EleanorRomance.RomanceState]::Route=3
        [EleanorRomance.RomanceState]::MotherState=2
        [EleanorRomance.RomanceState]::RevVersion=2
    }
    if($kind -eq 'love'){
        [EleanorRomance.LoveState]::Start(70)
        [EleanorRomance.StoryCoreFacts]::Record(20)
    }
    if($kind -eq 'dual'){
        [EleanorRomance.DualState]::Accept()
    }
}
function Modern-Client($kind,$code){
    switch($kind){
        maid {return [EleanorRomance.MaidV2Story]::CreateChapter([int]$code)}
        rev {return [EleanorRomance.RevolutionV2Story]::CreateChapter([int]$code)}
        love {return [EleanorRomance.LoveStory]::CreateVisit([int]$code)}
        dual {return [EleanorRomance.DualStory]::CreateScene([string]$code)}
    }
}
function Graph-Paths($head,$prefix=''){
    $n=$head;$guard=0
    while($n){
        if(++$guard -gt 2000){throw 'Dialogue cycle'}
        if($n.choices.Count){
            for($i=0;$i -lt $n.choices.Count;$i++){
                $reply=$n.choices[$i].Item2
                if($reply -and $reply.endAction -ne $null){
                    throw 'Choice reply endAction is skipped by native SelectChoice: '+$reply.plainText
                }
                Graph-Paths $reply ($prefix+[string]$i)
            }
            return
        }
        $n=$n.nextDialogue
    }
    return ,$prefix
}
function Play-Path($head,$path=''){
    $n=$head;$p=0;$guard=0
    while($n){
        if(++$guard -gt 2000){throw 'Dialogue cycle during playback'}
        if($n.startAction){$n.startAction.Invoke()}
        $n.ExecuteEndAction()
        if($n.choices.Count){
            $i=if($p -lt $path.Length){[int]::Parse($path.Substring($p++,1))}else{0}
            Assert ($n.IsChoiceEnabledAt($i)) "Disabled authored choice $i"
            $c=$n.choices[$i]
            if($c.Item3){$c.Item3.Invoke()}
            $n=$c.Item2
        }else{$n=$n.nextDialogue}
    }
}
function Graph-Text($head){
    $pending=[System.Collections.Generic.Stack[Dialogue]]::new()
    $seen=[System.Collections.Generic.HashSet[Dialogue]]::new()
    $pending.Push($head)
    while($pending.Count){
        $node=$pending.Pop()
        if(!$node -or !$seen.Add($node)){continue}
        $node.plainText
        if($node.nextDialogue){$pending.Push($node.nextDialogue)}
        foreach($option in $node.choices){if($option.Item2){$pending.Push($option.Item2)}}
    }
}
$qaPaths=0
$qaChoicePaths=0
$qaScenes=@{
    maid=@(8,12,13,14,15,16,17,29,18,19,23,30,20,21,22,24,25,26,27,28)
    rev=@(280..290)
    love=@(1..10)
    dual=@('dv01','dv02','dv03','dv04','dv05','dv06','dv07','dv08','dv09','dv10','dv11','dv12','dv13')
}
foreach($kind in @('maid','rev','love','dual')){
    foreach($code in $qaScenes[$kind]){
        Reset-Modern $kind $code
        $client=Modern-Client $kind $code
        Assert ($null -ne $client) "Missing $kind $code"
        $paths=@(Graph-Paths $client.mainDialogue)
        $qaChoicePaths += $paths.Count
        "SCENE: $kind $code | $($paths.Count) choice paths | $($paths.Count * 4) replays | $($client.clientIntent)"
        foreach($path in $paths){
            foreach($deal in @('none','fair','discount','over')){
                Reset-Modern $kind $code
                $client=Modern-Client $kind $code;Use-Client $client
                Assert ([PlayerStore]::TestReleaseStock.Count -eq 0) "$kind $code spawned stock while queueing"
                Play-Path $client.mainDialogue $path
                if($client.tryInterceptDismiss){
                    if($deal -ne 'none'){
                        $item=New-Item '1' 1;$item.unitValue=100
                        $paid=switch($deal){fair{100}discount{70}over{150}}
                        if($client.clientIntent -eq [StoreClient+ClientIntent]::SELL){
                            $store.playerCash-=$paid
                            $client.onItemSold.Invoke($item,$paid)
                        }else{$client.onItemBought.Invoke($item,$paid)}
                    }
                    $store.TryPlayerDismissCurrentClient($true)
                    Play-Path $ui.currentDialog
                }
                switch($kind){
                    maid {
                        if($code -eq 15){
                            $expected=switch($path){'0'{17}'1'{16}'2'{280}}
                            Assert ([EleanorRomance.RomanceState]::Chapter -eq $expected) "Maid world choice $path lost its result"
                        }elseif($code -eq 23){
                            Assert ([EleanorRomance.MaidState]::Flag('v2.wilde_intro_done')) "Maid Wilde intro did not commit"
                        }elseif($code -eq 29){
                            Assert ([EleanorRomance.MaidState]::Flag('v2.apron_prep_done')) "Maid apron prep did not commit"
                        }elseif($code -eq 30){
                            Assert ([EleanorRomance.MaidState]::Flag('v2.p1_settled_done')) "Maid P1 settled did not commit"
                        }else{
                            Assert ([EleanorRomance.MaidState]::Progress -ge $code) "Maid $code did not commit"
                        }
                    }
                    rev {Assert ([EleanorRomance.RevolutionV2State]::Progress -eq $code) "Revolution $code did not commit"}
                    love {
                        Assert ([EleanorRomance.LoveState]::PendingVisit -eq 0 -and [EleanorRomance.LoveState]::LastImportantDay -eq 80) "Love $code did not commit"
                    }
                    dual {Assert ([EleanorRomance.DualState]::Done($code)) "Harem $code did not commit"}
                }
                $qaPaths++
            }
        }
    }
}
"PASS: $qaChoicePaths distinct authored choice paths, $qaPaths choice/trade replays across 54 scenes."

# The rewritten closing choices must lead to the chosen person's reaction;
# hugging both goes straight to the shared ending, without a kiss reaction.
foreach($option in 0..2){
    Reset-Modern dual dv13
    $client=Modern-Client dual dv13;Use-Client $client
    $choice=Choice-Node $client.mainDialogue
    $head=$choice.choices[$option].Item2
    $text=@(Graph-Text $head)
    Assert (($text -contains 'er_dual_dv13_b002_01') -eq ($option -eq 0)) 'Closing kiss selected the wrong Eleanor reaction'
    Assert (($text -contains 'er_dual_dv13_b003_01') -eq ($option -eq 1)) 'Closing kiss selected the wrong Lydia reaction'
    Assert (@($text | Where-Object {$_ -eq 'er_dual_dv13_b004_01'}).Count -eq 1) 'Closing branch lost or duplicated the common ending'
    $history=@(Render-ArrestHistory $head)
    Assert (@($history | Where-Object {$_ -eq 'er_name_lydia: er_dual_dv13_b004_07'}).Count -eq 1) 'Closing companion line recorded as Eleanor'
    Assert ($history -contains 'name_eleanor: er_dual_dv13_b004_03') 'Eleanor closing line recorded as the companion'
    if($option -eq 0){
        Assert ($history -contains 'name_eleanor: er_dual_dv13_b002_01') 'Eleanor kiss recorded under the wrong name'
    }
    if($option -eq 1){
        Assert ($history -contains 'er_name_lydia: er_dual_dv13_b003_01') 'Lydia kiss recorded under the wrong name'
    }
    Play-Path $client.mainDialogue ([string]$option)
    Assert ([EleanorRomance.DualState]::Done('dv13') -and [EleanorRomance.DualState]::Relation -eq 2 -and
        [EleanorRomance.DualState]::Flag('d.act4')) 'Closing choice failed to confirm the relationship'
}
foreach($scene in @('dv12','dv13')){
    Reset-Modern dual $scene
    foreach($block in 1..4){[EleanorRomance.DualState]::SetInt(('cursor.'+$scene+'_b'+$block.ToString('000')),99)}
    [EleanorRomance.DualState]::SetInt('cursor.dv11_b004',8)
    $client=Modern-Client dual $scene
    Assert ($client.mainDialogue.plainText -eq ('er_dual_'+$scene+'_b001_01')) 'Old closing offset skipped the new manuscript'
    foreach($block in 1..4){Assert ([EleanorRomance.DualState]::Int(('cursor.'+$scene+'_b'+$block.ToString('000'))) -eq 0) 'Old closing branch offset survived the rewrite'}
    Assert ([EleanorRomance.DualState]::Int('cursor.dv11_b004') -eq 8) 'Closing migration touched an earlier scene'
    $client.mainDialogue.ExecuteEndAction()
    $saved=[System.Collections.Generic.Dictionary[string,string]]::new([ModHelper]::TestData)
    [ModHelper]::TestData=[System.Collections.Generic.Dictionary[string,string]]::new($saved)
    $resumed=Modern-Client dual $scene
    Assert ($resumed.mainDialogue.plainText -eq ('er_dual_'+$scene+'_b001_02')) 'Updated closing scene failed to resume normally'
    Reset-Modern dual $scene
    [EleanorRomance.DualState]::Complete($scene)
    [EleanorRomance.DualState]::SetInt(('cursor.'+$scene+'_b001'),4)
    $null=Modern-Client dual $scene
    Assert ([EleanorRomance.DualState]::Done($scene) -and [EleanorRomance.DualState]::Int(('cursor.'+$scene+'_b001')) -eq 4) 'Rewrite reset an already completed scene'
}
'PASS: rewritten closing kiss/hug branches, companion names, relationship commit and one-time old-offset recovery.'

# Ordinary new runs must reach the confession without buying a maid project.
Reset-Modern common 20
[EleanorRomance.RomanceState]::NextVisitDay=70
Assert ([EleanorRomance.StoryDirector]::PendingChapterForDay(80) -eq 20) 'Ordinary confession blocked by P2'
Reset-Modern common 12
$client=[EleanorRomance.MaidV2Story]::CreateEntry();Use-Client $client
Assert ($client.mainDialogue.plainText -like 'er_v06_c11*') 'Common final savings scene was skipped'
Play-Path $client.mainDialogue
Assert ([EleanorRomance.RomanceState]::Chapter -eq 13 -and [EleanorRomance.RomanceState]::Savings -eq 800 -and ![EleanorRomance.MaidState]::Active) 'Common savings fallback failed'

# A declined/unsettled v2 detective-fee choice must not idle until day 42 or
# force the paid-job entry text.
Reset-Modern maid 12
[EleanorRomance.MaidV2State]::GapPaid=$false
[EleanorRomance.MaidV2State]::GapChoice=2
[EleanorRomance.RomanceState]::Savings=500
$station.dayCounter=31
Assert ([EleanorRomance.StoryDirector]::PendingChapterForDay(31) -eq 12) 'Declined v2 gap choice keeps chapter 12 blocked before day 42'
$client=Modern-Client maid 12;Use-Client $client
Assert ($client.mainDialogue.plainText -like 'er_v06_c11*') 'Declined v2 gap choice forced the paid entry scene'
Play-Path $client.mainDialogue
Assert ([EleanorRomance.RomanceState]::Chapter -eq 13 -and [EleanorRomance.RomanceState]::Savings -eq 800 -and ![EleanorRomance.MaidState]::Active) 'Declined v2 gap fallback did not advance'

# Promise precedes stock/trading; actual payment occurs only when the wrap starts.
foreach($choice in @('0','1')){
    Reset-Modern maid 8
    $store.playerCash=500
    $client=Modern-Client maid 8;Use-Client $client
    Play-Path $client.mainDialogue $choice
    Assert ([PlayerStore]::TestReleaseStock.Count -eq 1 -and $store.playerCash -eq 500) 'Promise charged or stock missing'
    $item=New-Item '1' 1;$item.unitValue=100
    $store.playerCash-=100;$client.onItemSold.Invoke($item,100)
    Assert ($store.playerCash -eq 400 -and ![EleanorRomance.MaidV2State]::GapPaid) 'Prepared native wrap charged the loan'
    # Simulate restoring the uncommitted customer after the native sale was saved.
    $client=Modern-Client maid 8;Use-Client $client
    Play-Path $client.mainDialogue
    Assert ([PlayerStore]::TestReleaseStock.Count -eq 1) 'Reload duplicated scavenger stock'
    $store.TryPlayerDismissCurrentClient($true);Play-Path $ui.currentDialog
    $expected=if($choice -eq '0'){200}else{400}
    Assert ($store.playerCash -eq $expected) "Incorrect shortfall debit for choice $choice"
    Assert ([EleanorRomance.MaidV2State]::GapPaid -eq ($choice -eq '0')) 'Loan result disagrees with choice'
    $before=$store.playerCash
    Play-Path $ui.currentDialog
    Assert ($store.playerCash -eq $before) 'Loan duplicated on repeated playback'
}
Reset-Modern maid 8
$store.playerCash=299
$client=Modern-Client maid 8
Assert (!(Choice-Node $client.mainDialogue).IsChoiceEnabledAt(0)) 'Unaffordable promise is enabled'
'PASS: ordinary new-run confession, common savings scene, pre-trade promise, exact loan, refusal, affordability and interrupted-visit recovery.'

# Stock exists at visit time, all leaf choices reach it, and replay cannot duplicate it.
foreach($code in @(280,287,288,289)){
    Reset-Modern rev $code
    $client=Modern-Client rev $code;Use-Client $client
    Play-Path $client.mainDialogue
    $expected=if($code -eq 287){5}else{4}
    Assert ([PlayerStore]::TestReleaseStock.Count -eq $expected) "Revolution $code has no selling stock: $([PlayerStore]::TestReleaseStock -join ',')"
    Play-Path $client.mainDialogue
    Assert ([PlayerStore]::TestReleaseStock.Count -eq $expected) "Revolution $code duplicates stock"
}
foreach($pair in @(@('maid',20),@('dual','dv08'))){
    Reset-Modern $pair[0] $pair[1]
    $client=Modern-Client $pair[0] $pair[1];Use-Client $client
    Play-Path $client.mainDialogue
    Assert ([PlayerStore]::TestReleaseStock.Count -eq 5) "$($pair[0]) $($pair[1]) has incomplete selling stock: $([PlayerStore]::TestReleaseStock -join ',')"
    if($pair[0] -eq 'dual'){
        Assert ([PlayerStore]::TestReleaseStock -contains 'cup_noodle' -and [PlayerStore]::TestReleaseStock -contains 'kotton_fabric') 'The ration scene offered unrelated goods.'
    }
    Play-Path $client.mainDialogue
    Assert ([PlayerStore]::TestReleaseStock.Count -eq 5) "$($pair[0]) $($pair[1]) duplicates stock"
}
'PASS: all four revolution sellers plus maid a3c1 and harem dv08 produce stock after dialogue exactly once.'

$visits=[EleanorRomance.StoryDirector].Assembly.GetType('EleanorRomance.ChapterVisits')
$staticMethods=[Reflection.BindingFlags]'Public,NonPublic,Static'
foreach($case in @(@('love_trade_wall','scrap_metal'),@('maid_trade_shutters','screwdriver'),@('rev_trade_wrist','wire_cutter'))){
    Reset-Modern common 20
    $chapter=$visits.GetMethod('Find',$staticMethods).Invoke($null,@($case[0]))
    foreach($replay in 1..2){
        $client=$visits.GetMethod('Trade',$staticMethods).Invoke($null,@($chapter));Use-Client $client
        if($replay -eq 1){Assert ([PlayerStore]::TestReleaseStock.Count -eq 0) "$($case[0]) stocked before its intro"}
        Play-Path $client.mainDialogue
        Assert ([PlayerStore]::TestReleaseStock.Count -eq 4 -and [PlayerStore]::TestReleaseStock[0] -ceq $case[1]) "$($case[0]) lost or duplicated its lot"
    }
}
'PASS: all three chapter sellers stock their four-item lots after the intro and do not duplicate them on re-entry.'

Reset-Modern maid 20
$routine=[EleanorRomance.MaidBusiness]::CreateEvent(911);Use-Client $routine
Assert ($routine.isOfferWholesale -and $routine.wholesaleDiscount -eq -30 -and !$routine.isRegularSellDisable) 'Routine seller lost wholesale or individual purchases.'
[EmporiumEntry]::TestfrontInvinvElement=New-Inventory
[EmporiumEntry]::TestbackInvinvElement=New-Inventory
foreach($value in @(30,70,100)){
    $item=New-Item '1' 1;$item.unitValue=$value
    (Inventory-Items ([EmporiumEntry]::TestfrontInvinvElement)).Add($item)
}
Assert ($store.GetWholesalePrice() -eq 140) 'Native routine wholesale quote for 200 credits of goods should be 140.'
[EmporiumEntry]::TestfrontInvinvElement=$null
[EmporiumEntry]::TestbackInvinvElement=$null
[PlayerStore]::TestBlockedItem='welder'
Play-Path $routine.mainDialogue
Assert (([PlayerStore]::TestReleaseStock -join ',') -ceq 'nuts_metal,common_electronic,nuts_metal,shampoo') 'Routine stock did not use the native material and household draws.'
$stockDraws.toolTable='wire_cutter'
[PlayerStore]::TestBlockedItem=$null
$routine=[EleanorRomance.MaidBusiness]::CreateEvent(911);Use-Client $routine
Play-Path $routine.mainDialogue
Assert (([PlayerStore]::TestReleaseStock -join ',') -ceq 'nuts_metal,common_electronic,nuts_metal,shampoo,welder') 'Partial placement rerolled the tool or duplicated existing goods.'
[EleanorRomance.MaidState]::SetInt('biz.routine.serial',1)
$stockDraws.householdTable='missing_item'
$routine=[EleanorRomance.MaidBusiness]::CreateEvent(911);Use-Client $routine
Play-Path $routine.mainDialogue
Assert ([PlayerStore]::TestReleaseStock.Count -eq 10 -and [PlayerStore]::TestReleaseStock -contains 'wire_cutter' -and [PlayerStore]::TestReleaseStock[9] -eq 'toothpaste') 'A new visit did not draw its own batch or use the fallback for an unknown item.'
$stockDraws.householdTable='shampoo'
Assert (!([EleanorRomance.MaidBusiness]::CreateEvent(912)).isOfferWholesale) 'A buying visit offered wholesale.'
[EleanorRomance.MaidState]::SetInt('biz.routine.serial',2)
$routine=[EleanorRomance.MaidBusiness]::CreateEvent(911);Use-Client $routine
[EleanorRomance.MaidState]::Flag(('biz.'+$routine.identifier+'.stock'),$true)
Play-Path $routine.mainDialogue
Assert ([PlayerStore]::TestReleaseStock.Count -eq 10) 'A lot fully offered by the previous version restocked after an upgrade.'
'PASS: routine seller offers a 30% lot discount, per-visit rolls and a stable retry after partial placement.'

# Same-day harem follow-up must pass through the public scheduler.
Reset-Modern dual 20
foreach($id in @('entry','dv01','dv02','dv03','dv04')){[EleanorRomance.DualState]::Complete($id)}
[EleanorRomance.DualState]::SetSceneDay('dv04',80)
[EleanorRomance.RomanceState]::LastQueuedDay=80
[EleanorRomance.MaidState]::LastImportantDay=80
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and [EleanorRomance.DualState]::PendingId -eq 'dv05') 'Evening visit blocked by public scheduler'
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1) 'Evening visit queued twice'
Reset-Modern love 21
[EleanorRomance.LoveState]::PendingVisit=1
[EleanorRomance.LoveState]::NextVisitDay=80
[EleanorRomance.RomanceState]::LastQueuedDay=80
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and [EleanorRomance.LoveState]::PendingVisit -eq 1) 'Love visit cannot recover on its reserved day'
'PASS: public scheduler accepts exactly one same-day harem follow-up and recovers an interrupted love visit.'

Reset-Modern love 24
$client=Modern-Client love 10;Use-Client $client
$n=$client.mainDialogue;$sec=$null
while($n){if($n.title -eq 'SEC'){$sec=$n;break};$n=$n.nextDialogue}
Assert ($null -ne $sec) 'Wedding has no companion dialogue'
$history=@(Render-ArrestHistory $sec)
Assert ($history[0] -like 'er_name_sophia:*') 'Wedding companion is recorded as Eleanor'
'PASS: wedding companion records Sophia through the native dialogue dispatcher.'

# World facts must select the right dialogue in the actual clients, including
# the later contract settlement after returning the drive.
foreach($route in @(1,2)){
    Reset-Modern love 21
    [EleanorRomance.RomanceState]::Route=$route
    $client=Modern-Client love 8
    $expected=if($route -eq 1){'er_love_la3_s2_pre_e1_01'}else{'er_love_la3_s2_pre_01'}
    Assert ($client.mainDialogue.plainText -eq $expected) 'Proposal used the wrong research outcome'
    foreach($small in @($false,$true)){
        [EleanorRomance.LoveState]::A3SmallWedding=$small
        $client=Modern-Client love 10
        $block=if($small){'la3_s4_small'}else{'la3_s4'}
        if($route -eq 1){$block+='_e1'}
        Assert ($client.mainDialogue.plainText -eq "er_love_${block}_01") 'Wedding ignored the guest list or research outcome'
    }
    foreach($code in @(17,26)){
        Reset-Modern maid $code
        [EleanorRomance.RomanceState]::Route=$route
        $client=Modern-Client maid $code;Use-Client $client
        $block=if($code -eq 17){'v2_a1c5'}else{'v2_a4c2'}
        $block+=if($route -eq 1){'_exchange'}else{'_s0'}
        Assert ($client.mainDialogue.plainText -eq "er_maid_v2_${block}_01") 'Maid dialogue used the wrong drive/mother facts'
        Play-Path $client.mainDialogue
        if($client.tryInterceptDismiss){$store.TryPlayerDismissCurrentClient($true);Play-Path $ui.currentDialog}
        Assert ([EleanorRomance.MaidState]::Progress -ge $code) 'Conditional maid scene failed to commit'
    }
}
Reset-Modern dual 20
$haremPage=[EleanorRomance.EndingPages].GetMethod('HaremPage',[Reflection.BindingFlags]'NonPublic,Static')
foreach ($work in @(0,1)) {
    [EleanorRomance.RomanceState]::WorkState=$work
    Assert ($haremPage.Invoke($null,@()).Text -ceq 'er_cg_shop_caption' -and
        [EleanorRomance.RomanceState]::WorkState -eq $work) 'E4 changed the authored caption or the stored employment result.'
}

$endingShapes=@{}
foreach($route in @(1,2)){
    Reset-Modern love 24
    [EleanorRomance.RomanceState]::Route=$route
    [EleanorRomance.LoveState]::Act3Done=$true
    $page=[EleanorRomance.EndingPages]::TryLoveCompletion()
    Assert ($null -ne $page) 'Safe research choice lost the romance ending'
    $endingShapes["love$route"]=$page.TitleKey+'|'+$page.CgKey
    $flavor=if($route -eq 1){'research_returned'}else{'research_public'}
    $afterword=[EleanorRomance.EndingPages].GetMethod('LoveAfterword',[Reflection.BindingFlags]'NonPublic,Static').Invoke($null,@())
    Assert ($page.Text -eq 'er_cg_wedding_caption' -and $afterword.Text -like "*er_ending_love_02_${flavor}*") 'Romance ending lost its research background'
    Reset-Modern maid 28
    [EleanorRomance.RomanceState]::Route=$route
    [EleanorRomance.RomanceState]::Romance=1
    [EleanorRomance.MaidState]::Contract=3
    [EleanorRomance.MaidState]::Progress=28
    $page=[EleanorRomance.EndingPages]::TryMaidCompletion()
    Assert ($null -ne $page) 'Safe research choice lost the attendant ending'
    Assert ($page.Text -ceq 'er_ending_maid_04') 'Maid CG includes epilogue prose'
    $endingShapes["maid$route"]=$page.TitleKey+'|'+$page.CgKey
    Reset-Modern dual 20
    [EleanorRomance.RomanceState]::Route=$route
    [EleanorRomance.DualState]::Complete('dv13')
    [EleanorRomance.DualState]::Relation=2
    Assert ($null -eq [EleanorRomance.EndingPages]::TryDualCompletion()) 'Confirmation alone skipped the final visit'
    [EleanorRomance.DualState]::Flag('cg.shop.finished',$true)
    $page=[EleanorRomance.EndingPages]::TryDualCompletion()
    Assert ($null -ne $page -and $page.Text -ceq 'er_cg_shop_caption') 'Safe research choice lost the harem ending'
    $endingShapes["dual$route"]=$page.TitleKey+'|'+$page.CgKey
}
foreach($kind in @('love','maid','dual')){
    Assert ($endingShapes["${kind}1"] -eq $endingShapes["${kind}2"]) 'Research choice split a relationship ending'
}
'PASS: both safe research choices reach the same three relationship endings; research background remains conditional.'
'PASS: both research outcomes, both wedding guest lists, mother/drive facts, and fixed E4 caption with either job status.'

# Current common chapters: carry every drive/threat answer through to its
# commit, and verify all three world decisions through the actual trade wrap.
foreach($code in @(13,14)){
    Reset-Modern common $code
    $paths=@(Graph-Paths ([EleanorRomance.EleanorStory]::CreateClient($code)).mainDialogue)
    foreach($path in $paths){
        Reset-Modern common $code
        $client=[EleanorRomance.EleanorStory]::CreateClient($code);Use-Client $client
        Play-Path $client.mainDialogue $path
        Assert ([EleanorRomance.RomanceState]::Chapter -eq ($code+1)) "Common $code choice failed to advance"
        if($code -eq 13){Assert ([EleanorRomance.RomanceState]::DriveState -eq 1) 'Common drive custody lost'}
    }
}
Reset-Modern common 15
$paths=@(Graph-Paths ([EleanorRomance.EleanorStory]::CreateClient(15)).mainDialogue)
foreach($path in $paths){
    Reset-Modern common 15
    $client=[EleanorRomance.EleanorStory]::CreateClient(15);Use-Client $client
    Play-Path $client.mainDialogue $path
    if($path.StartsWith('1')){
        Assert ($client.clientIntent -eq [StoreClient+ClientIntent]::BUY) 'Protect decision did not open trade'
        $store.TryPlayerDismissCurrentClient($true);Play-Path $ui.currentDialog
    }
    $expectedRoute=switch($path.Substring(0,1)){'0'{1}'1'{2}'2'{3}}
    $expectedChapter=if($expectedRoute -eq 3){280}else{18}
    $expectedMother=if($expectedRoute -eq 3){2}else{1}
    Assert ([EleanorRomance.RomanceState]::Route -eq $expectedRoute -and
        [EleanorRomance.RomanceState]::Chapter -eq $expectedChapter -and
        [EleanorRomance.RomanceState]::MotherState -eq $expectedMother) 'Common world decision committed the wrong outcome'
}
foreach($route in @(1,2)){
    foreach($choice in @('0','1')){
        Reset-Modern common 20
        [EleanorRomance.RomanceState]::Route=$route
        [EleanorRomance.RomanceState]::FairDeals=3
        [EleanorRomance.RomanceState]::UncleReported=$true
        $client=[EleanorRomance.EleanorStory]::CreateClient(20);Use-Client $client
        Assert ($null -ne (Choice-Node $client.mainDialogue)) 'Eligible confession lost its relationship choice'
        $expectedBlock=if($route -eq 1){'er_v06_c19_b101_return_01'}else{'er_v06_c19_b101_01'}
        Assert ($client.mainDialogue.plainText -eq $expectedBlock) 'Confession invented a guard after the case was dismissed'
        Play-Path $client.mainDialogue $choice
        $expected=if($choice -eq '0'){1}else{3}
        Assert ([EleanorRomance.RomanceState]::Romance -eq $expected -and
            [EleanorRomance.StoryCoreFacts]::Done(20) -and
            [EleanorRomance.RomanceState]::Chapter -eq 21) 'Confession/friendship failed to commit'
    }
}
Reset-Modern common 20
[EleanorRomance.RomanceState]::FairDeals=2
[EleanorRomance.RomanceState]::UncleReported=$true
$client=[EleanorRomance.EleanorStory]::CreateClient(20);Use-Client $client
Assert ($null -eq (Choice-Node $client.mainDialogue)) 'Ineligible confession offered a relationship choice'
Play-Path $client.mainDialogue
Assert ([EleanorRomance.RomanceState]::Romance -eq 3) 'Ineligible confession failed to remain friends'
'PASS: common drive/threat choices, all three world outcomes, eligible love/friend choices and the positive-deal boundary.'
foreach($kind in @('common','maid')){
    foreach($choice in @('0','2')){
        Reset-Modern $kind 15
        $news=[StoreEventManager]::new();$station.storeEventManager=$news
        $client=[EleanorRomance.EleanorStory]::CreateClient(15);Use-Client $client
        Assert ($client.nonShootable -and !$client.forceShootable -and !$client.CanReport()) "$kind Eleanor lost protection"
        Play-Path $client.mainDialogue $choice
        $returning=$choice -eq '0'
        $expectedCash=if($returning){5300}else{5000}
        $expectedNews=if($returning){0}else{1}
        foreach($replay in 1..2){
            Assert ($store.playerCash -eq $expectedCash -and $news.futurEvents.Count -eq $expectedNews) "$kind drive choice $choice lost or duplicated its reward or news"
            if($replay -eq 1){[EleanorRomance.StoryDirector]::OnGameLoadedEarly()}
        }
        if(!$returning){
            Assert (!$news.IsEventActive('eleanorLeak') -and $news.IsEventActiveInDay('eleanorLeak',1) -and $news.futurEvents[0].startDay -eq 81) "$kind leak was not scheduled for tomorrow"
            $station.dayCounter++;$news.HandleFuturEvent()
            Assert ($news.IsEventActive('eleanorLeak') -and $news.futurEvents.Count -eq 0) "$kind leak was not published the following day"
        }
        $station.storeEventManager=$null
    }
}
'PASS: protected Eleanor, one 300-credit drive reward and next-day leak news on both common and attendant paths.'
foreach($rescued in @($false,$true)){
    Reset-Modern common 15
    [EleanorRomance.RomanceState]::Rescued=$rescued
    $text=@(Graph-Text ([EleanorRomance.EleanorStory]::CreateClient(15)).mainDialogue)
    Assert (($text -contains 'er_v06_c14_b003_05') -eq $rescued) 'Protection plan invented a prior arrest'
}
foreach($gift in @(1,3)){
    Reset-Modern common 20
    [EleanorRomance.RomanceState]::FairDeals=3
    [EleanorRomance.RomanceState]::UncleReported=$true
    [EleanorRomance.RomanceState]::ReturnGiftChoice=$gift
    $text=@(Graph-Text ([EleanorRomance.EleanorStory]::CreateClient(20)).mainDialogue)
    Assert ($text -contains 'er_v06_c19_b102_13' -and
        ($text -notcontains 'er_v06_c19_b102_15')) 'Confession closing was truncated or retained removed component callback'
}
'PASS: common protection/confession preserve arrest, release and gift history without component callback.'

# Mid-dialogue CG counter follow-ups for the 5 upgraded main-story CG visits.
Reset-Modern maid 12
$client=Modern-Client maid 12;Use-Client $client;$ui.currentDialog=$null
Play-Path $client.mainDialogue '0'
Assert ($null -ne $ui.currentDialog -and $ui.currentDialog.plainText -eq 'er_maid_v2_v2_a0c2_post_s0_01') 'v2_a0c2 signed path did not start hand-kiss PostCg dialogue'
$postPaths=@(Graph-Paths $ui.currentDialog)
Assert ($postPaths.Count -eq 1) 'v2_a0c2 PostCg should flow linearly without filler choices'
Play-Path $ui.currentDialog
Reset-Modern maid 12
$client=Modern-Client maid 12;Use-Client $client;$ui.currentDialog=$null
Play-Path $client.mainDialogue '1'
Assert ($null -eq $ui.currentDialog) 'v2_a0c2 declined path should not open hand-kiss PostCg'

Reset-Modern dual dv08
$client=Modern-Client dual dv08;Use-Client $client;$ui.currentDialog=$null
Play-Path $client.mainDialogue '0'
Assert ($null -ne $ui.currentDialog -and $ui.currentDialog.plainText -eq 'er_dual_dv08_b005_01') 'dv08 did not start PostCg counter banter before trade'
Play-Path $ui.currentDialog

Reset-Modern dual dv13
$client=Modern-Client dual dv13;Use-Client $client;$ui.currentDialog=$null
Play-Path $client.mainDialogue '0'
Assert ($null -ne $ui.currentDialog -and $ui.currentDialog.plainText -eq 'er_dual_dv13_b005_01') 'dv13 did not start PostCg trio banter'
$dv13PostHist=@(Render-ArrestHistory $ui.currentDialog)
Assert ($dv13PostHist -contains 'er_name_lydia: er_dual_dv13_b005_02') 'dv13 PostCg lost Lydia companion attribution'
Play-Path $ui.currentDialog

foreach($pair in @(@(285,'er_rev_v2_v2_r3c1_post_cg_01'),@(290,'er_rev_v2_v2_r4c4_post_cg_01'))){
    Reset-Modern rev $pair[0]
    $client=Modern-Client rev $pair[0];Use-Client $client;$ui.currentDialog=$null
    Play-Path $client.mainDialogue '0'
    Assert ($null -ne $ui.currentDialog -and $ui.currentDialog.plainText -eq $pair[1]) "Revolution $($pair[0]) did not start PostCg wrap-up"
    Play-Path $ui.currentDialog
}
'PASS: all 5 main-story mid-dialogue CG counter follow-ups (v2_a0c2, dv08, dv13, v2_r3c1, v2_r4c4) start and complete cleanly.'

# Regression for 4-route polish: Harem d01 opt-out -> Day 52 c19, dr_daily_1 trio rotation,
# Attendant same-day P1+P2 purchase (D52 v2_p1_settled -> D53 v2_a3c1), and rev-2 cursor migration.
Reset-Run 20
[EleanorRomance.RomanceState]::Chapter=20;[EleanorRomance.RomanceState]::NextVisitDay=52
[EleanorRomance.RomanceState]::MotherVisited=$true;[EleanorRomance.RomanceState]::MotherState=1
[EleanorRomance.RomanceState]::Route=2;[EleanorRomance.RomanceState]::DPreludeState=5
[EleanorRomance.StoryCoreFacts]::Record(19)
$station.dayCounter=51;$store.storeClientManager.clientStack.Clear()
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and $store.storeClientManager.clientStack[0].identifier -eq 'er_story_dual_d01') 'd01 did not queue on Day 51'
$d01=$store.storeClientManager.clientStack[0];$store.storeClientManager.clientStack.Clear();Use-Client $d01
Play-Path $d01.mainDialogue '1'
Assert ([EleanorRomance.DualState]::Entry -eq 3 -and ![EleanorRomance.DualState]::Active) 'd01 decline did not set Entry=3'
$station.dayCounter=52;$store.currentClientInstance=$null
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and $store.storeClientManager.clientStack[0].identifier -eq 'er_story_ch20') 'Day 52 did not fall through to c19 after declining d01'

Reset-Modern dual dv13;[EleanorRomance.DualState]::Relation=2;[EleanorRomance.DualState]::DailyIndex=0
$dc1=[EleanorRomance.DualStory]::CreateScene('daily');Assert ($dc1.identifier -eq 'er_story_dual_daily_1') 'DailyIndex 0 must open dr_daily_1'
Play-Path $dc1.mainDialogue
$dc2=[EleanorRomance.DualStory]::CreateScene('daily');Assert ($dc2.identifier -eq 'er_story_dual_daily_2') 'DailyIndex 1 must open dr_daily_2'
[EleanorRomance.DualState]::DailyIndex=2
$dc3=[EleanorRomance.DualStory]::CreateScene('daily');Assert ($dc3.identifier -eq 'er_story_dual_daily_3') 'DailyIndex 2 must open dr_daily_3'
Play-Path $dc3.mainDialogue;Assert ([EleanorRomance.DualState]::DailyIndex -eq 0) 'DailyIndex must wrap 2 -> 0'

Reset-Modern maid 19;$station.dayCounter=50
[EleanorRomance.MaidState]::Progress=19;[EleanorRomance.MaidState]::ProgressDay=50;[EleanorRomance.MaidV2State]::Act2Done=$true
[EleanorRomance.RomanceState]::Chapter=20;[EleanorRomance.RomanceState]::PendingChapter=0;[EleanorRomance.RomanceState]::NextVisitDay=52
[EleanorRomance.MaidState]::Flag('v2.wilde_intro_done',$true)
[EleanorRomance.MaidState]::Flag('p1.paid',$true);[EleanorRomance.MaidState]::SetInt('p1.day',51)
[EleanorRomance.MaidState]::Flag('p2.paid',$true);[EleanorRomance.MaidState]::SetInt('p2.day',51)
$station.dayCounter=52;$store.storeClientManager.clientStack.Clear();$store.currentClientInstance=$null
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and $store.storeClientManager.clientStack[0].identifier -eq 'er_story_v2_v2_p1_settled') 'Same-day P1+P2 purchase did not queue v2_p1_settled on Day 52'
$p1c=$store.storeClientManager.clientStack[0];$store.storeClientManager.clientStack.Clear();Use-Client $p1c
Play-Path $p1c.mainDialogue;$store.TryPlayerDismissCurrentClient($true);Play-Path $ui.currentDialog
Assert ([EleanorRomance.MaidProjects]::ResultShown(1) -and [EleanorRomance.MaidState]::Progress -eq 19) 'v2_p1_settled corrupted Progress or missed ResultShown(1)'
$station.dayCounter=53;$store.currentClientInstance=$null
[EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and $store.storeClientManager.clientStack[0].identifier -eq 'er_story_v2_v2_a3c1') 'Day 53 did not queue v2_a3c1 after v2_p1_settled'

[ModHelper]::SetModDataInt('eleanor_romance','er.text_rewrite_rev',2)
[ModHelper]::SetModData('eleanor_romance','er.dual.cursor.d01_b010','5')
[ModHelper]::SetModData('eleanor_romance','er.love.cursor.la3_s4','3')
[EleanorRomance.StoryDirector]::OnGameLoadedEarly()
Assert ([ModHelper]::GetModDataInt('eleanor_romance','er.text_rewrite_rev',0) -eq 3 -and [ModHelper]::GetModData('eleanor_romance','er.dual.cursor.d01_b010','') -eq '' -and [ModHelper]::GetModData('eleanor_romance','er.love.cursor.la3_s4','') -eq '') 'Rev-3 cursor migration did not clear stale v1.58 mid-visit cursors'
'PASS: d01 opt-out handoff, dr_daily_1 trio rotation, same-day P1+P2 sequence, and rev-3 cursor migration.'

# Maid v2 keep-research branch (v2_a1c4) must free nutrifruit seeds, and SettleDriveOutcome must heal old DriveState=4 saves.
Reset-Modern maid 16
[EleanorRomance.RomanceState]::Route=2
[EleanorRomance.RomanceState]::DriveState=2
$store.storeClientData.nutrifruitSeedsFreed=$false
$a1c4=Modern-Client maid 16;Use-Client $a1c4
Play-Path $a1c4.mainDialogue
Assert ([EleanorRomance.RomanceState]::DriveState -eq 4 -and $store.storeClientData.nutrifruitSeedsFreed) 'Maid v2_a1c4 did not free nutrifruit seeds.'
$store.storeClientData.nutrifruitSeedsFreed=$false
[EleanorRomance.StoryDirector]::OnGameLoadedEarly()
Assert ($store.storeClientData.nutrifruitSeedsFreed) 'OnGameLoadedEarly / SettleDriveOutcome did not heal DriveState=4 nutrifruit unlock.'
Reset-Modern maid 15
$store.storeClientData.nutrifruitSeedsFreed=$false
[EleanorRomance.RomanceState]::DriveState=2
$a1c3=Modern-Client maid 15;Use-Client $a1c3
Play-Path $a1c3.mainDialogue '0'
Assert ([EleanorRomance.RomanceState]::Route -eq 1 -and [EleanorRomance.RomanceState]::DriveState -eq 3 -and !$store.storeClientData.nutrifruitSeedsFreed) 'Maid v2_a1c3 return-drive branch unexpectedly freed nutrifruit seeds.'
'PASS: Maid v2_a1c4 frees nutrifruit seeds, old DriveState=4 saves self-heal on load, and return-drive stays locked.'

# Regression for private warning trust (CanConfess) and mother acquittal receipt across Love/Harem/Attendant routes.
Reset-Modern common 20
[EleanorRomance.RomanceState]::Route=1
[EleanorRomance.RomanceState]::FairDeals=3
[EleanorRomance.RomanceState]::UncleReported=$false
[EleanorRomance.RomanceState]::Rescued=$false
[EleanorRomance.RomanceState]::ThreatRecorded=$false
[EleanorRomance.RomanceState]::UncleWarned=$true
Assert ([EleanorRomance.StoryEngine]::CanConfess()) 'Private trap warning (UncleWarned) did not satisfy CanConfess() on Route 1.'
[EleanorRomance.RomanceState]::UncleWarned=$false
Assert (![EleanorRomance.StoryEngine]::CanConfess()) 'CanConfess() succeeded with zero trust/risk flags.'

foreach($pair in @(@('love',10),@('dual','dv13'),@('maid',26))){
    foreach($route in @(1,2)){
        Reset-Modern $pair[0] $pair[1]
        [EleanorRomance.RomanceState]::Route=$route
        [EleanorRomance.RomanceState]::ProtectionReady=($route -eq 2)
        [EleanorRomance.RomanceState]::DriveState=$(if($route -eq 2){4}else{3})
        [EleanorRomance.MaidWorldEvents]::State=0
        $c=Modern-Client $pair[0] $pair[1];Use-Client $c
        Play-Path $c.mainDialogue '0'
        $expectedState=if($route -eq 2){1}else{0}
        Assert ([EleanorRomance.MaidWorldEvents]::State -eq $expectedState) "$($pair[0]) $($pair[1]) route=$route left MaidWorldEvents.State=$([EleanorRomance.MaidWorldEvents]::State), expected $expectedState"
    }
}
'PASS: UncleWarned unlocks CanConfess() and Love/Harem/Attendant routes submit mother acquittal receipt only on Route 2.'

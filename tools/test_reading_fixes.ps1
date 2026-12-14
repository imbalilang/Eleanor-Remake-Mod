# Dot-source after the runtime harness; exercise actual choice actions and save data.
function Fix-Pick($head,$index) {
    $menu=Choice-Node $head
    Assert ($menu -and $menu.IsChoiceEnabledAt($index)) 'Reading-fix choice is unexpectedly unavailable.'
    $choice=$menu.choices[$index]
    if($choice.Item3){$choice.Item3.Invoke()}
    return $choice.Item2
}

# The component itself must be on the counter before the choice appears.
Reset-Run 9
$store.playerCash=100
$c=[EleanorRomance.EleanorStory]::CreateClient(9);Use-Client $c
$displayNode=$c.mainDialogue
while($displayNode -and -not $displayNode.startAction){$displayNode=$displayNode.nextDialogue}
Assert ($displayNode -and $displayNode.startAction) 'Return gift has no counter-display action.'
$null=$displayNode.startAction.Invoke()
$display=[GraphUtils]::TestLastGift
Assert ($display -and $display.identifier -ceq 'common_electronic' -and
    ![GeneralHelper]::IsItemOwned($display) -and
    [EleanorRomance.RomanceState]::ReturnGiftDisplayId -eq $display.GetUniqueID()) 'Return gift was not visible on the counter before the choice.'
Assert (![ItemFeatureHelper]::IsSecondHand($display)) 'Return gift was incorrectly marked second-hand and could not be packed.'
$accepted=Fix-Pick $c.mainDialogue 0
Assert ([object]::ReferenceEquals($display,[GraphUtils]::TestLastGift) -and
    [GeneralHelper]::IsItemOwned($display) -and
    [EleanorRomance.RomanceState]::ReturnGiftChoice -eq 1 -and
    [EleanorRomance.RomanceState]::ReturnGiftDisplayId -eq 0) 'The accepted gift was not the displayed component.'
Finish-Dialogue $accepted
Assert ([EleanorRomance.RomanceState]::Chapter -eq 10) 'The accepted display gift did not advance the chapter.'
'PASS: return gift is displayed on the counter before the choice and handed over in place.'

# Affordability is both a UI predicate and a selection-time check.
Reset-Run 9
$store.playerCash=20
$c=[EleanorRomance.EleanorStory]::CreateClient(9);Use-Client $c
$menu=Choice-Node $c.mainDialogue
Assert ($menu.IsChoiceEnabledAt(1)) 'Return gift did not allow the exact price.'
$store.playerCash=19
Assert (!$menu.IsChoiceEnabledAt(1)) 'Return gift allowed payment below 20.'
$last=[GraphUtils]::TestLastGift
$menu.choices[1].Item3.Invoke()
Finish-Dialogue $menu.choices[1].Item2
Assert ($store.playerCash -eq 19 -and [object]::ReferenceEquals($last,[GraphUtils]::TestLastGift) -and
    [EleanorRomance.RomanceState]::ReturnGiftChoice -eq 0 -and [EleanorRomance.RomanceState]::Chapter -eq 9) 'Stale payment selection granted a free gift or advanced.'
'PASS: return-gift affordability and selection-time balance recheck.'

foreach($index in @(0,1)) {
    Reset-Run 9
    $store.playerCash=100
    [GraphUtils]::TestRemaining=1
    $c=[EleanorRomance.EleanorStory]::CreateClient(9);Use-Client $c
    $response=Fix-Pick $c.mainDialogue $index
    Finish-Dialogue $response
    Assert ($store.playerCash -eq 100 -and [EleanorRomance.RomanceState]::ReturnGiftChoice -eq 0 -and
        [EleanorRomance.RomanceState]::Chapter -eq 9 -and [PlayerStore]::TestDismissCount -eq 0) 'Full inventory charged, consumed or completed the return gift.'
    Assert ([object]::ReferenceEquals((Choice-Node $response),(Choice-Node $c.mainDialogue))) 'Failed gift did not return to its live menu.'
    [GraphUtils]::TestRemaining=0
    $response=Fix-Pick $response $index
    $received=[GraphUtils]::TestLastGift
    $expectedCash=100-20*$index
    Assert ($null -ne $received -and $store.playerCash -eq $expectedCash -and
        [EleanorRomance.RomanceState]::ReturnGiftChoice -eq $index+1) 'Gift retry did not commit delivery and payment.'
    # Replay an action, then reconstruct from a saved run before the response ends.
    (Choice-Node $c.mainDialogue).choices[$index].Item3.Invoke()
    $snapshot=[System.Collections.Generic.Dictionary[string,string]]::new([ModHelper]::TestData)
    [ModHelper]::TestData=[System.Collections.Generic.Dictionary[string,string]]::new($snapshot)
    $retry=[EleanorRomance.EleanorStory]::CreateClient(9);Use-Client $retry
    Assert ($null -eq (Choice-Node $retry.mainDialogue)) 'Delivered return gift offered another choice after reload.'
    Finish-Dialogue $retry.mainDialogue
    Assert ($store.playerCash -eq $expectedCash -and [object]::ReferenceEquals($received,[GraphUtils]::TestLastGift) -and
        [EleanorRomance.RomanceState]::Chapter -eq 10 -and [PlayerStore]::TestDismissCount -eq 1) 'Gift reload duplicated the reward/payment or lost progression.'
}
'PASS: free/paid return-gift full-inventory retry, refund, saved response and duplicate-action protection.'

Reset-Run 9
$store.playerCash=0
$c=[EleanorRomance.EleanorStory]::CreateClient(9);Use-Client $c
$displayNode=$c.mainDialogue
while($displayNode -and -not $displayNode.startAction){$displayNode=$displayNode.nextDialogue}
$null=$displayNode.startAction.Invoke()
$display=[GraphUtils]::TestLastGift
Finish-Dialogue (Fix-Pick $c.mainDialogue 2)
Assert ([EleanorRomance.RomanceState]::ReturnGiftChoice -eq 3 -and [EleanorRomance.RomanceState]::Chapter -eq 10 -and
    [EleanorRomance.RomanceState]::ReturnGiftDisplayId -eq 0 -and $display.identifier -ceq 'common_electronic' -and
    $store.playerCash -eq 0 -and [object]::ReferenceEquals($display,[GraphUtils]::TestLastGift)) 'Declining the return gift changed cash/items or failed to continue.'
'PASS: declining return gift clears the counter display, preserves cash/items and advances normally.'

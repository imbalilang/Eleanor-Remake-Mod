using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;

namespace EleanorRomance
{
    [HarmonyPatch(typeof(StoreShutterButton), nameof(StoreShutterButton.OpenShutter))]
    internal static class ChapterOpenShutterPatch
    {
        private static bool Prefix()
        {
            if (!LoveA2Closing.Enabled || PlayerStore.Instance?.storeState != PlayerStore.StoreState.MORNING) return true;
            ChapterMorningPatch.CheckMorning(atShutter: true);
            return !EndingPageUI.PageOpen && !ChapterVisits.Talking;
        }
    }

    // At the bell the native opening has finished building the queue, including future/special clients.
    [HarmonyPatch(typeof(PlayerStore), nameof(PlayerStore.TryCallNextClient))]
    internal static class ChapterDayOffBellPatch
    {
        private static bool Prefix(PlayerStore __instance)
        {
            if (!LoveA2Closing.Enabled || !RomanceState.StoryActive) return true;
            return !EndingPageUI.PageOpen && !ChapterVisits.Talking && !ChapterVisits.ClosingSceneActive && !MaidGalaClosing.Active;
        }
    }

    [HarmonyPatch(typeof(StoreShutterButton), nameof(StoreShutterButton.EndAndClose))]
    internal static class ChapterCloseShutterPatch
    {
        private static bool Prefix(StoreShutterButton __instance)
        {
            if (!LoveA2Closing.Enabled || !RomanceState.StoryActive) return true;
            if (ChapterVisits.Talking || ChapterVisits.ClosingSceneActive || MaidGalaClosing.Active || EndingPageUI.PageOpen
                || PlayerStore.Instance?.storeState != PlayerStore.StoreState.OPEN) return false;
            if (LoveA2Closing.OwnsTonight || MaidGalaClosing.OwnsTonight) return true;
            if (!MaidGalaClosing.TryAtClosing() && !ChapterVisits.AtClosing(__instance.EndAndClose)) return true;
            var storeUi = StoreUIManager.Instance;
            if (!ReferenceEquals(storeUi, null))
            {
                var panel = storeUi.closeShutterConfirmationPanel;
                if (!ReferenceEquals(panel, null) && panel != null) panel.SetActive(false);
            }
            return false;
        }
    }

    [HarmonyPatch(typeof(StoreDoor), nameof(StoreDoor.OnClick))]
    internal static class ChapterWindowDoorPatch
    {
        private static bool Prefix()
            => !LoveA2Closing.Enabled || !RomanceState.StoryActive
                || (!ChapterVisits.Talking && !ChapterVisits.ClosingSceneActive && !MaidGalaClosing.Active && !EndingPageUI.PageOpen);
    }

    [HarmonyPatch(typeof(StoreBedroll), nameof(StoreBedroll.OnClick))]
    internal static class ChapterWindowBedrollPatch
    {
        private static bool Prefix()
            => !LoveA2Closing.Enabled || !RomanceState.StoryActive
                || (!ChapterVisits.Talking && !ChapterVisits.ClosingSceneActive && !MaidGalaClosing.Active && !EndingPageUI.PageOpen);
    }

    [HarmonyPatch(typeof(MapUIManager), nameof(MapUIManager.OpenUI))]
    internal static class ChapterWindowMapPatch
    {
        private static bool Prefix()
            => !LoveA2Closing.Enabled || !RomanceState.StoryActive
                || (!ChapterVisits.Talking && !ChapterVisits.ClosingSceneActive && !MaidGalaClosing.Active && !EndingPageUI.PageOpen);
    }

    [HarmonyPatch(typeof(EmporiumEntry), nameof(EmporiumEntry.OnLeaveStore))]
    internal static class ChapterWindowLeaveStorePatch
    {
        private static void Prefix() => ChapterVisits.OnLeaveStore();
    }

    // Keyboard/controller advance must reveal hidden text before consuming a line.
    [HarmonyPatch(typeof(DialogUIManager), nameof(DialogUIManager.OnAdvancePressed))]
    internal static class ChapterStageAdvancePatch
    {
        private static bool Prefix() => !CgStageBackdrop.RestoreIfHidden();
    }

    [HarmonyPatch(typeof(DialogUIManager), nameof(DialogUIManager.ContinueConversation))]
    internal static class ChapterWindowDialogueContinuePatch
    {
        private static bool Prefix(DialogUIManager __instance) => ChapterVisits.CanAdvance(__instance);
    }

    [HarmonyPatch(typeof(DialogUIManager), nameof(DialogUIManager.RemoveCurrentDialog))]
    internal static class ChapterWindowDialogueRemovePatch
    {
        private static void Postfix(DialogUIManager __instance) => ChapterVisits.OnDialogueAborted(__instance);
    }

    [HarmonyPatch(typeof(DialogUIManager), nameof(DialogUIManager.StartDialogue))]
    internal static class ChapterWindowDialogueStartPatch
    {
        private static void Postfix(DialogUIManager __instance, bool __result)
        {
            if (__result) ChapterVisits.OnExternalDialogueStarted(__instance.currentDialog);
        }
    }

    [HarmonyPatch(typeof(DialogUIManager), nameof(DialogUIManager.EndConversation))]
    internal static class ChapterWindowDialogueEndPatch
    {
        private static void Prefix(DialogUIManager __instance) => ChapterVisits.OnConversationEnded(__instance);
    }

    // The game adds late, future and mod customers after the ordinary list. Recheck at service
    // time as well, since existing saves or a mid-day arrival can change the queue again.
    [HarmonyPatch(typeof(PlayerStore), nameof(PlayerStore.GetNextClient))]
    internal static class ChapterServingOrderPatch
    {
        private static void Prefix(PlayerStore __instance)
        {
            if (!LoveA2Closing.Enabled || !RomanceState.StoryActive) return;
            LoveDirector.EnsureA2FirstLast(__instance.storeClientManager);
            DualClosingDay.ServeReservedGuestFirst(__instance.storeClientManager);
        }
    }

    [HarmonyPatch(typeof(StoreClientManager), nameof(StoreClientManager.HandleNormalClient))]
    internal static class ChapterTradeQueuePatch
    {
        [ThreadStatic] internal static HashSet<StoreClient> WalkIns;
        private static StoreClientManager queueOwner;
        private static HashSet<StoreClient> todaysWalkIns;
        private static int queueDay;
        private static void Prefix() => WalkIns = ChapterVisits.Active ? new HashSet<StoreClient>() : null;
        private static void Postfix(StoreClientManager __instance)
        {
            queueOwner = __instance;
            queueDay = DualState.Today;
            todaysWalkIns = WalkIns;
            WalkIns = null;
            TryInsert(__instance);
        }
        internal static bool OnlyOrdinaryGuestsRemain(StoreClientManager manager)
        {
            if (manager?.clientStack == null) return false;
            if (manager.clientStack.Count == 0) return true;
            return manager == queueOwner && queueDay == DualState.Today && todaysWalkIns != null
                && manager.clientStack.All(c => c == null || (todaysWalkIns.Contains(c) && IsOrdinary(c)));
        }

        internal static bool IsOrdinary(StoreClient client) => client != null && !client.isWanted && !client.isSecurity
            && !client.isSentenceOfficer && client.dismissable && client.clientIntent != StoreClient.ClientIntent.DIALOGUE
            && string.IsNullOrEmpty(client.sourceModId) && string.IsNullOrEmpty(client.attractedItemId)
            && string.IsNullOrEmpty(client.eventSourceId) && !VanillaEleanorBridge.IsOurClient(client);

        internal static void TryInsert(StoreClientManager manager)
        {
            if (manager == null || manager != queueOwner || queueDay != DualState.Today) return;
            var picked = todaysWalkIns;
            var stack = manager.clientStack;
            if (picked == null || stack == null || stack.Any(ChapterVisits.IsChapterClient)
                || ChapterVisits.IsChapterClient(PlayerStore.Instance?.currentClientInstance?.GetClientBlueprint())) return;
            var due = ChapterVisits.TradeDue();
            if (due == null) return;
            for (int i = 1; i < stack.Count; i++)
            {
                // Keep a walk-in between the preceding main chapter and this independent transaction.
                if (!picked.Contains(stack[i - 1]) || !picked.Contains(stack[i])
                    || !IsOrdinary(stack[i - 1]) || !IsOrdinary(stack[i])) continue;
                stack[i] = ChapterVisits.Trade(due);
                break;
            }
        }
        private static void Finalizer() => WalkIns = null;
    }

    [HarmonyPatch(typeof(StoreClientManager), nameof(StoreClientManager.PickClient))]
    internal static class ChapterRandomWalkInPatch
    {
        private static void Postfix(StoreClient __result)
        {
            if (ChapterTradeQueuePatch.IsOrdinary(__result))
                ChapterTradeQueuePatch.WalkIns?.Add(__result);
        }
    }
}

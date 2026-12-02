using System;

namespace EleanorRomance
{
    /// <summary>
    /// Attendant-route Act 4 gala close: on the scheduled evening (v2_a4c3, code 27),
    /// attempting to close the shop walks Eleanor up to the window with tonight's
    /// gala invitation. After the visit and gala CG finish, the shop closes and skips
    /// the evening directly into sleep (matching LoveA2Closing).
    /// </summary>
    internal static class MaidGalaClosing
    {
        private const string SleepDay = "gala.sleep_day";
        private static bool closingActive;
        private static bool finishing;
        private static object sleepTicket;

        internal static bool Active => closingActive;
        internal static bool OwnsTonight => finishing;
        internal static void CancelTimer() => sleepTicket = null;

        internal static void Reset()
        {
            closingActive = false;
            finishing = false;
            sleepTicket = null;
        }

        internal static bool IsDue(int day)
        {
            if (!MaidV2Story.Enabled || !RomanceState.StoryActive || !MaidState.Active) return false;
            if (!RomanceState.EpilogueDone || MaidState.Progress != 26) return false;
            if (MaidV2State.GalaInvited || MaidV2State.Ended) return false;
            int due = MaidState.ProgressDay + 2;
            return day >= due;
        }

        internal static void OnLoaded()
        {
            if (!LoveA2Closing.Enabled || !RomanceState.StoryActive || !MaidState.Active) return;
            var store = PlayerStore.Instance;
            if (MaidV2State.GalaInvited && MaidState.Int(SleepDay, -1) == MaidState.Today
                && store != null && store.storeState != PlayerStore.StoreState.MORNING)
            {
                finishing = true;
                CloseAndSleep(store, MaidState.Today);
            }
        }

        internal static bool TryAtClosing()
        {
            if (!LoveA2Closing.Enabled || !RomanceState.StoryActive || closingActive || finishing || EndingPageUI.PageOpen)
                return false;
            var store = PlayerStore.Instance;
            var manager = store?.storeClientManager;
            if (store == null || manager?.clientStack == null
                || store.storeState != PlayerStore.StoreState.OPEN
                || store.currentClientInstance != null) return false;
            if (!IsDue(MaidState.Today)) return false;

            var client = MaidV2Story.CreateChapter(27);
            if (client == null) return false;
            ModHelper.SetClientSource(client, ModConstants.ModId);
            manager.AddNextClient(client);
            store.TryCallNextClient();
            if (store.currentClientInstance?.GetClientBlueprint() == client)
            {
                closingActive = true;
                return true;
            }
            manager.clientStack.Remove(client);
            return false;
        }

        internal static void FinishFromVisit()
        {
            closingActive = false;
            if (finishing) return;
            int day = MaidState.Today;
            var store = PlayerStore.Instance;
            bool closeNight = LoveA2Closing.Enabled && store != null && store.storeState == PlayerStore.StoreState.OPEN;
            if (closeNight)
            {
                finishing = true;
                MaidState.SetInt(SleepDay, day);
                store.callNextWhenPossible = false;
            }
            Action afterCg = closeNight ? () => CloseAndSleep(store, day) : (Action)null;
            if (!EndingPageUI.ShowStoryScene("er_story_cg_gala_title", "er_event_maid_gala_cg",
                "er_story_cg_gala_text", afterCg))
            {
                afterCg?.Invoke();
            }
        }

        private static void CloseAndSleep(PlayerStore store, int day)
        {
            if (!LoveA2Closing.Enabled || !finishing || store == null
                || MaidState.Today != day || !ReferenceEquals(store, PlayerStore.Instance)) return;
            try
            {
                if (store.storeState == PlayerStore.StoreState.OPEN) StoreShutterButton.Instance.EndAndClose();
                if (store.storeState != PlayerStore.StoreState.CLOSED) return;
                ScheduleSleep(store, day);
            }
            catch (Exception ex)
            {
                ModEntry.LogError("Maid gala close interrupted: " + ex);
            }
        }

        private static void ScheduleSleep(PlayerStore store, int day)
        {
            if (sleepTicket != null) return;
            var ticket = new object();
            sleepTicket = ticket;
            store.visitLeftTonight = 0;
            StoreUIManager.Instance.EnableBackingBlock();
            ModHelper.StartCoroutine(ModConstants.ModId, MetaHelper.WaitAndDo(4.1f, () =>
            {
                if (!LoveA2Closing.Enabled || !ReferenceEquals(sleepTicket, ticket)) return;
                sleepTicket = null;
                if (MaidState.Today != day || store.storeState != PlayerStore.StoreState.CLOSED) return;
                EndOfDayUIManager.Instance.InitUI();
                EndOfDayUIManager.Instance.OnEndDayButtonClick();
            }));
        }
    }
}

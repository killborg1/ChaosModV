using System.Windows;
using System.Windows.Controls;

namespace ConfigApp.Tabs.Voting
{
    public class GeneralTab : Tab
    {
        private readonly List<Grid> m_Grids = new();

        private CheckBox? m_EnableVoting = null;
        private ComboBox? m_OverlayMode = null;
        private CheckBox? m_EnableRandomEffect = null;
        private TextBox? m_SecsBeforeVoting = null;
        private TextBox? m_PermittedUserNames = null;
        private TextBox? m_VoteablePrefix = null;
        private CheckBox? m_EnableProportionalVoting = null;
        private CheckBox? m_EnableProportionalVotingRetainInitialChance = null;

        private static void SetupSettingsGrid(ChaosGrid grid)
        {
            grid.PushNewColumn(new GridLength(340f));
            grid.PushNewColumn(new GridLength(10f));
            grid.PushNewColumn(new GridLength(150f));
            grid.PushNewColumn(new GridLength(250f));
            grid.PushNewColumn(new GridLength(10f));
            grid.PushNewColumn(new GridLength());
        }

        private void SetGridsEnabled(bool state)
        {
            foreach (var grid in m_Grids)
                grid.IsEnabled = state;
        }

        protected override void InitContent()
        {
            PushNewColumn(new GridLength(1f, GridUnitType.Star));

            SetRowHeight(new GridLength(120f));

            var headerGrid = new ChaosGrid();
            headerGrid.PushNewColumn(new GridLength(1f, GridUnitType.Star));

            headerGrid.SetRowHeight(new GridLength(80f));
            headerGrid.PushRowElement(new TextBlock()
            {
                Text = "Эта функция позволяет зрителям голосовать за один из случайно выбранных эффектов каждый раз, когда заканчивается таймер," +
                " используя чат выбранной платформы.\nНиже находятся необходимые настройки." +
                "\nПодробнее: \"chaosmod/README/voting/voting.txt\".",
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center
            });
            headerGrid.PopRow();

            m_EnableVoting = new CheckBox()
            {
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center,
                Content = "Включить голосование"
            };
            m_EnableVoting.Click += (sender, eventArgs) =>
            {
                SetGridsEnabled(m_EnableVoting.IsChecked.GetValueOrDefault());
            };
            headerGrid.PushRowElement(m_EnableVoting);

            headerGrid.Grid.HorizontalAlignment = HorizontalAlignment.Stretch;

            PushRowElement(headerGrid.Grid);
            PopRow();

            SetRowHeight(new GridLength(120f));

            var bodyGrid = new ChaosGrid();
            SetupSettingsGrid(bodyGrid);

            bodyGrid.PushRowSpacedPair("Режим отображения голосования", m_OverlayMode = new ComboBox()
            {
                ItemsSource = new string[]
                {
                    "Сообщения в чате",
                    "Оверлей в игре",
                    "OBS Overlay"
                }
            });
            bodyGrid.PushRowSpacedPair("Добавить вариант «Случайный эффект»", m_EnableRandomEffect = Utils.GenerateCommonCheckBox());
            bodyGrid.PopRow();

            bodyGrid.PushRowSpacedPair("Разрешать голосование в чате за X секунд до нового эффекта\n" +
                "(0 — голосовать можно сразу; значение 1 недопустимо)", m_SecsBeforeVoting = Utils.GenerateCommonNumericOnlyTextBox());
            bodyGrid.PushRowSpacedPair("Разрешить голосование только этим пользователям (через , )", m_PermittedUserNames = new TextBox()
            {
                Width = 200f,
                Height = 20f
            });
            bodyGrid.PopRow();

            bodyGrid.PushRowSpacedPair("Использовать символ перед номером варианта", m_VoteablePrefix = new TextBox()
            {
                Width = 40f,
                Height = 20f,
                MaxLength = 1
            });

            m_Grids.Add(bodyGrid.Grid);

            PushRowElement(bodyGrid.Grid);
            PopRow();

            PushRowElement(new TextBlock()
            {
                Text = "---------- Пропорциональное голосование ----------",
                HorizontalAlignment = HorizontalAlignment.Center
            });
            PopRow();

            var footerGrid = new ChaosGrid();
            SetupSettingsGrid(footerGrid);

            footerGrid.SetRowHeight(new GridLength(20f));
            footerGrid.PushRowSpacedPair("Включить пропорциональное голосование", m_EnableProportionalVoting = Utils.GenerateCommonCheckBox());
            footerGrid.PushRowSpacedPair("Учитывать исходный шанс эффекта", m_EnableProportionalVotingRetainInitialChance = Utils.GenerateCommonCheckBox());

            m_Grids.Add(footerGrid.Grid);

            PushRowElement(footerGrid.Grid);

            SetGridsEnabled(false);
        }

        public override void OnLoadValues()
        {
            if (m_EnableVoting is not null)
            {
                m_EnableVoting.IsChecked = OptionsManager.VotingFile.ReadValue("EnableVoting", false, "EnableTwitchVoting");
                SetGridsEnabled(m_EnableVoting.IsChecked.GetValueOrDefault());
            }
            if (m_OverlayMode is not null)
                m_OverlayMode.SelectedIndex = OptionsManager.VotingFile.ReadValue("VotingOverlayMode", 0, "TwitchVotingOverlayMode");
            if (m_EnableRandomEffect is not null)
                m_EnableRandomEffect.IsChecked = OptionsManager.VotingFile.ReadValue("RandomEffectVoteableEnable", true, "TwitchRandomEffectVoteableEnable");
            if (m_SecsBeforeVoting is not null)
                m_SecsBeforeVoting.Text = $"{OptionsManager.VotingFile.ReadValue("VotingSecsBeforeVoting", 0, "TwitchVotingSecsBeforeVoting")}";
            if (m_PermittedUserNames is not null)
                m_PermittedUserNames.Text = OptionsManager.VotingFile.ReadValue<string>("PermittedUsernames", null, "TwitchPermittedUsernames");
            if (m_VoteablePrefix is not null)
                m_VoteablePrefix.Text = OptionsManager.VotingFile.ReadValue("VoteablePrefix", "");
            if (m_EnableProportionalVoting is not null)
                m_EnableProportionalVoting.IsChecked = OptionsManager.VotingFile.ReadValue("VotingChanceSystem", false, "TwitchVotingChanceSystem");
            if (m_EnableProportionalVotingRetainInitialChance is not null)
                m_EnableProportionalVotingRetainInitialChance.IsChecked = OptionsManager.VotingFile.ReadValue("VotingChanceSystemRetainChance", true,
                    "TwitchVotingChanceSystemRetainChance");
        }

        public override void OnSaveValues()
        {
            OptionsManager.VotingFile.WriteValue("EnableVoting", m_EnableVoting?.IsChecked);
            OptionsManager.VotingFile.WriteValue("VotingOverlayMode", m_OverlayMode?.SelectedIndex);
            OptionsManager.VotingFile.WriteValue("RandomEffectVoteableEnable", m_EnableRandomEffect?.IsChecked);
            OptionsManager.VotingFile.WriteValueAsInt("VotingSecsBeforeVoting", m_SecsBeforeVoting?.Text);
            OptionsManager.VotingFile.WriteValue("PermittedUsernames", m_PermittedUserNames?.Text);
            OptionsManager.VotingFile.WriteValue("VoteablePrefix", m_VoteablePrefix?.Text);
            OptionsManager.VotingFile.WriteValue("VotingChanceSystem", m_EnableProportionalVoting?.IsChecked);
            OptionsManager.VotingFile.WriteValue("VotingChanceSystemRetainChance", m_EnableProportionalVotingRetainInitialChance?.IsChecked);
        }
    }
}

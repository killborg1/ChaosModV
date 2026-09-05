using System.IO;
using System.Net.Http;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using ConfigApp.Tabs;
using ConfigApp.Tabs.Settings;
using ConfigApp.Tabs.Voting;
using Newtonsoft.Json.Linq;
using static ConfigApp.Effects;

namespace ConfigApp
{
    public partial class MainWindow : Window
    {
        private readonly Dictionary<string, Tab> m_Tabs = new()
        {
            //{ "Meta", new MetaTab() },
            { "Настройки", new SettingsTab() },
            { "Голосование", new VotingTab() },
            { "Мастерская", new WorkshopTab() },
            { "Ещё", new MoreTab() }
        };
        private readonly Dictionary<string, TabItem> m_TabItems = new();

        private bool m_bInitializedTitle = false;

        private Dictionary<string, TreeMenuItem>? m_TreeMenuItemsMap = null;
        private List<TreeMenuItem>? m_TreeMenuItemsAll = null;
        private List<TreeMenuItem>? m_TreeMenuItemsFiltered = null;

        private Dictionary<string, EffectData>? m_EffectDataMap = null;

        private bool m_InitializedTabs = false;

        public MainWindow()
        {
            Init();
        }

        private void Init()
        {
            InitializeComponent();

            if (!m_InitializedTabs)
            {
                m_InitializedTabs = true;

                foreach (var tab in m_Tabs)
                {
                    var tabItem = new TabItem()
                    {
                        Header = tab.Key,
                        Background = new SolidColorBrush(Color.FromRgb(0xF0, 0xF0, 0xF0)),
                        BorderBrush = new SolidColorBrush(Color.FromRgb(0xD3, 0xD3, 0xD3))
                    };

                    var grid = new Grid();

                    tab.Value.Init(grid);

                    tabItem.Content = grid;

                    root_tabcontrol.Items.Add(tabItem);

                    m_TabItems[tab.Key] = tabItem;
                }
            }

            if (!m_bInitializedTitle)
            {
                m_bInitializedTitle = true;

                Title += " (v" + Info.VERSION + ")";
            }

            CheckForUpdates();

            OptionsManager.ReadFiles();

            foreach (var tab in m_Tabs)
                tab.Value.OnLoadValues();

            m_EffectDataMap = new Dictionary<string, EffectData>();

            ParseConfigFile();

            ParseEffectsFile();

            InitEffectsTreeView();

            // Check write permissions
            try
            {
                if (!File.Exists(".writetest"))
                {
                    using (File.Create(".writetest"))
                    {

                    }

                    File.Delete(".writetest");
                }
            }
            catch (Exception e) when (e is UnauthorizedAccessException || e is FileNotFoundException)
            {
                MessageBox.Show("Нет прав на запись в текущую папку. Запустите программу с правами администратора или разрешите запись в эту папку.",
                    "Нет доступа на запись", MessageBoxButton.OK, MessageBoxImage.Error);

                Application.Current.Shutdown();
            }
        }

        private void OnTabSelectionChanged(object sender, SelectionChangedEventArgs eventArgs)
        {
            if (eventArgs.OriginalSource is not TabControl)
                return;

            foreach (var tab in m_TabItems)
            {
                if (tab.Value.IsSelected)
                {
                    m_Tabs[tab.Key].OnTabSelected();
                    break;
                }
            }
        }

        private async void CheckForUpdates()
        {
            var httpClient = new HttpClient();

            try
            {
                string newVersion = await httpClient.GetStringAsync("https://raw.githubusercontent.com/gta-chaos-mod/ChaosModV/refs/heads/master/version.txt");

                if (Info.VERSION != newVersion)
                    update_available_button.Visibility = Visibility.Visible;
                else
                    update_available_label.Text = "У вас установлена последняя версия мода!";
            }
            catch (HttpRequestException)
            {
                update_available_label.Text = "Не удалось проверить наличие обновлений!";
            }
        }

        private EffectData GetEffectData(string effectId)
        {
            // Create EffectData in case effect wasn't saved yet
            if (m_EffectDataMap?.TryGetValue(effectId, out EffectData? effectData) is not true)
            {
                effectData = new EffectData();
                m_EffectDataMap?.Add(effectId, effectData);
            }

                        if (EffectsMap.TryGetValue(effectId, out var builtInInfo) && string.IsNullOrWhiteSpace(effectData.CustomName))
                effectData.CustomName = RussianEffectNames.Get(effectId, builtInInfo.Name);

            return effectData;
        }
        private void ParseConfigFile()
        {
            // Meta Effects
            meta_effects_spawn_dur.Text = $"{OptionsManager.ConfigFile.ReadValue("NewMetaEffectSpawnTime", 600)}";
            meta_effects_timed_dur.Text = $"{OptionsManager.ConfigFile.ReadValue("MetaEffectDur", 95)}";
            meta_effects_short_timed_dur.Text = $"{OptionsManager.ConfigFile.ReadValue("MetaShortEffectDur", 65)}";
        }

        private void WriteConfigFile()
        {
            // Meta Effects
            OptionsManager.ConfigFile.WriteValueAsInt("NewMetaEffectSpawnTime", meta_effects_spawn_dur.Text);
            OptionsManager.ConfigFile.WriteValueAsInt("MetaEffectDur", meta_effects_timed_dur.Text);
            OptionsManager.ConfigFile.WriteValueAsInt("MetaShortEffectDur", meta_effects_short_timed_dur.Text);
        }

        private void ParseEffectsFile()
        {
            bool isJson = OptionsManager.EffectsFile.FoundFilePath.EndsWith(".json");
            foreach (string key in OptionsManager.EffectsFile.GetKeys())
            {
                EffectData effectData;
                if (isJson)
                    effectData = Utils.ValueObjectToEffectData(OptionsManager.EffectsFile.ReadValue<JObject>(key));
                else
                    effectData = Utils.ValueStringToEffectData(OptionsManager.EffectsFile.ReadValue<string>(key));

                m_EffectDataMap?.Add(key, effectData);
            }
        }

        private void WriteEffectsFile()
        {
            OptionsManager.EffectsFile.ResetFile();

            foreach (var (effectId, _) in EffectsMap)
            {
                var effectData = GetEffectData(effectId);

                var json = new JObject();
                if (effectData.Enabled is not null)
                    json["enabled"] = effectData.Enabled;
                if (effectData.CustomTime is not null)
                    json["customTime"] = effectData.CustomTime;
                if (effectData.ExcludedFromVoting is not null)
                    json["excludedFromVoting"] = effectData.ExcludedFromVoting;
                if (effectData.TimedType is not null)
                    json["permanent"] = effectData.TimedType == EffectTimedType.Permanent;
                if (effectData.ShortcutKeycode is not null)
                    json["shortcutKeycode"] = effectData.ShortcutKeycode;
                if (effectData.TimedType is not null)
                    json["timedType"] = (int)effectData.TimedType;
                if (effectData.WeightMult is not null)
                    json["weightMult"] = effectData.WeightMult;
                if (effectData.CustomName is not null)
                    json["customName"] = effectData.CustomName;

                OptionsManager.EffectsFile.WriteValue(effectId, json);
            }

            OptionsManager.EffectsFile.WriteFile();
        }

        private void InitEffectsTreeView()
        {
            effects_user_effects_search.Clear();

            m_TreeMenuItemsMap = new Dictionary<string, TreeMenuItem>();
            m_TreeMenuItemsAll = new List<TreeMenuItem>();

            var playerParentItem = new TreeMenuItem("Игрок");
            var vehicleParentItem = new TreeMenuItem("Транспорт");
            var pedsParentItem = new TreeMenuItem("Персонажи");
            var screenParentItem = new TreeMenuItem("Экран");
            var timeParentItem = new TreeMenuItem("Время");
            var weatherParentItem = new TreeMenuItem("Погода");
            var miscParentItem = new TreeMenuItem("Разное");
            var metaParentItem = new TreeMenuItem("Мета");

            var sortedEffects = new SortedDictionary<string, (string EffectId, EffectCategory EffectCategory)>();

            foreach (var pair in EffectsMap)
            {
                if (pair.Value.Name is null)
                    continue;

                sortedEffects.Add(RussianEffectNames.Get(pair.Key, pair.Value.Name) + "\u0001" + pair.Key, (EffectId: pair.Key, pair.Value.EffectCategory));
            }

            foreach (var effect in sortedEffects)
            {
                var effectName = effect.Key.Split('\u0001')[0];
                var effectMisc = effect.Value;
                var effectData = GetEffectData(effectMisc.EffectId);

                var menuItem = new TreeMenuItem(effectName);
                menuItem.OnConfigureClick = () =>
                {
                    var effectInfo = EffectsMap[effectMisc.EffectId];

                    var effectConfig = new EffectConfig(effectMisc.EffectId, effectData, effectInfo);
                    effectConfig.ShowDialog();

                    if (!effectConfig.IsSaved)
                        return;

                    effectData = effectConfig.GetNewData();
                    if (m_EffectDataMap is not null)
                        m_EffectDataMap[effectMisc.EffectId] = effectData;
                    menuItem.IsColored = effectData.TimedType == EffectTimedType.Permanent;
                };
                menuItem.OnCheckedClick = () =>
                {
                    effectData.Enabled = menuItem.IsChecked;
                };
                menuItem.IsColored = effectData.TimedType == EffectTimedType.Permanent;
                menuItem.IsChecked = effectData.Enabled ?? true;
                m_TreeMenuItemsMap.Add(effectMisc.EffectId, menuItem);

                switch (effectMisc.EffectCategory)
                {
                case EffectCategory.Player:
                    playerParentItem.AddChild(menuItem);
                    break;
                case EffectCategory.Vehicle:
                    vehicleParentItem.AddChild(menuItem);
                    break;
                case EffectCategory.Peds:
                    pedsParentItem.AddChild(menuItem);
                    break;
                case EffectCategory.Screen:
                    screenParentItem.AddChild(menuItem);
                    break;
                case EffectCategory.Time:
                    timeParentItem.AddChild(menuItem);
                    break;
                case EffectCategory.Weather:
                    weatherParentItem.AddChild(menuItem);
                    break;
                case EffectCategory.Misc:
                    miscParentItem.AddChild(menuItem);
                    break;
                case EffectCategory.Meta:
                    metaParentItem.AddChild(menuItem);
                    break;
                }
            }

            m_TreeMenuItemsAll.Add(playerParentItem);
            m_TreeMenuItemsAll.Add(vehicleParentItem);
            m_TreeMenuItemsAll.Add(pedsParentItem);
            m_TreeMenuItemsAll.Add(screenParentItem);
            m_TreeMenuItemsAll.Add(timeParentItem);
            m_TreeMenuItemsAll.Add(weatherParentItem);
            m_TreeMenuItemsAll.Add(miscParentItem);

            m_TreeMenuItemsFiltered = m_TreeMenuItemsAll.ToList();
            effects_user_effects_tree_view.ItemsSource = m_TreeMenuItemsFiltered;

            meta_effects_tree_view.Items.Clear();
            meta_effects_tree_view.Items.Add(metaParentItem);

            foreach (var treeMenuItem in m_TreeMenuItemsAll.Append(metaParentItem))
                treeMenuItem.UpdateCheckedAccordingToChildrenStatus();
        }

        private void OnUserEffectSearchTextChanged(object sender, TextChangedEventArgs e)
        {
            var filterText = effects_user_effects_search.Text?.Trim();

            if (m_TreeMenuItemsAll is not null && m_TreeMenuItemsFiltered is not null)
            {
                m_TreeMenuItemsFiltered.Clear();
                foreach (var parentMenuItem in m_TreeMenuItemsAll)
                {
                    if (string.IsNullOrWhiteSpace(filterText))
                    {
                        m_TreeMenuItemsFiltered.Add(parentMenuItem);
                        continue;
                    }

                    if (parentMenuItem.Children == null)
                        continue;

                    foreach (var childMenuItem in parentMenuItem.Children)
                    {
                        if (childMenuItem.Text.Contains(filterText, StringComparison.InvariantCultureIgnoreCase))
                            m_TreeMenuItemsFiltered.Add(childMenuItem);
                    }
                }
            }
            effects_user_effects_tree_view.Items.Refresh();
        }

        private void OnlyNumbersPreviewTextInput(object sender, TextCompositionEventArgs e)
        {
            Utils.HandleOnlyNumbersPreviewTextInput(sender, e);
        }

        private void NoSpacePreviewKeyDown(object sender, KeyEventArgs e)
        {
            Utils.HandleNoSpacePreviewKeyDown(sender, e);
        }

        private void NoCopyPastePreviewExecuted(object sender, ExecutedRoutedEventArgs e)
        {
            Utils.HandleNoCopyPastePreviewExecuted(sender, e);
        }

        private void OnUserSaveClick(object sender, RoutedEventArgs e)
        {
            // Config migration stuff
            bool oldIniFilesExist = false;
            if (OptionsManager.ConfigFile.FoundFilePath == "config.ini" || OptionsManager.VotingFile.FoundFilePath == "twitch.ini"
                || OptionsManager.EffectsFile.FoundFilePath == "effects.ini")
            {
                oldIniFilesExist = true;
                if (MessageBox.Show("Теперь файлы настроек находятся в подпапке configs/. Нажмите OK, чтобы переместить их туда. " +
                    "Если захотите запускать старые версии мода, файлы придётся вернуть обратно. Продолжить?", "ChaosModV", MessageBoxButton.OKCancel, MessageBoxImage.Warning)
                    != MessageBoxResult.OK)
                    return;
            }

            if (oldIniFilesExist || OptionsManager.ConfigFile.FoundFilePath == "configs/config.ini" || OptionsManager.VotingFile.FoundFilePath == "configs/twitch.ini" || OptionsManager.VotingFile.FoundFilePath == "configs/voting.ini"
                || OptionsManager.EffectsFile.FoundFilePath == "configs/effects.ini")
            {
                oldIniFilesExist = true;
                if (MessageBox.Show("ВНИМАНИЕ: начиная с версии 2.2 файлы настроек автоматически переводятся в новый формат JSON. Нажмите OK, чтобы выполнить перенос. " +
                    "После этого текущие настройки нельзя будет использовать в старых версиях мода. Старые файлы будут сохранены в configs/old/. Продолжить?", "ChaosModV", MessageBoxButton.OKCancel, MessageBoxImage.Warning)
                 != MessageBoxResult.OK)
                    return;
            }

            if (oldIniFilesExist)
            {
                Directory.CreateDirectory("configs/old");
                File.Move(OptionsManager.ConfigFile.FoundFilePath, $"configs/old/{Path.GetFileName(OptionsManager.ConfigFile.FoundFilePath)}", true);
                File.Move(OptionsManager.VotingFile.FoundFilePath, $"configs/old/{Path.GetFileName(OptionsManager.VotingFile.FoundFilePath)}", true);
                File.Move(OptionsManager.EffectsFile.FoundFilePath, $"configs/old/{Path.GetFileName(OptionsManager.EffectsFile.FoundFilePath)}", true);
            }

            WriteConfigFile();
            WriteEffectsFile();

            foreach (var tab in m_Tabs)
                tab.Value.OnSaveValues();

            OptionsManager.WriteFiles();

            // Reload saved config to show the "new" (saved) settings
            foreach (var tab in m_Tabs)
                tab.Value.OnLoadValues();

            OptionsManager.DeleteCompatFiles();

            MessageBox.Show("Настройки сохранены!\nЕсли мод уже запущен, нажмите CTRL + L в игре два раза, чтобы перезагрузить конфигурацию.", "ChaosModV", MessageBoxButton.OK, MessageBoxImage.Information);
        }

        private void OnUserResetClick(object sender, RoutedEventArgs e)
        {
            MessageBoxResult result = MessageBox.Show("Точно сбросить все настройки?", "ChaosModV",
                MessageBoxButton.YesNo, MessageBoxImage.Question);

            if (result == MessageBoxResult.Yes)
            {
                OptionsManager.ResetFiles();

                result = MessageBox.Show("Сбросить также настройки голосования?", "ChaosModV",
                    MessageBoxButton.YesNo, MessageBoxImage.Question);

                if (result == MessageBoxResult.Yes)
                    OptionsManager.VotingFile.ResetFile();

                Init();

                MessageBox.Show("Настройки возвращены к значениям по умолчанию!", "ChaosModV", MessageBoxButton.OK, MessageBoxImage.Information);
            }
        }

        public void OpenModPageEvent(object sender, RoutedEventArgs eventArgs)
        {
            Utils.OpenURL("https://www.gta5-mods.com/scripts/chaos-mod-v-beta");
        }
    }
}

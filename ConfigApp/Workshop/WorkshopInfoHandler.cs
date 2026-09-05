using System.Windows;
using System.Windows.Input;

namespace ConfigApp.Workshop
{
    public class WorkshopInfoHandler : ICommand
    {
        public event EventHandler? CanExecuteChanged = null;

        private readonly WorkshopSubmissionItem m_SubmissionItem;

        public WorkshopInfoHandler(WorkshopSubmissionItem submissionItem)
        {
            m_SubmissionItem = submissionItem;
        }

        public bool CanExecute(object? parameter)
        {
            return true;
        }

        public void Execute(object? parameter)
        {
            MessageBox.Show($@"Название: {m_SubmissionItem.Name}
Автор: {m_SubmissionItem.Author}
Версия: {m_SubmissionItem.Version}
ID: {m_SubmissionItem.Id}
SHA256: {m_SubmissionItem.Sha256}

Описание: {m_SubmissionItem.Description}", "Информация о работе", MessageBoxButton.OK, MessageBoxImage.None);
        }
    }
}

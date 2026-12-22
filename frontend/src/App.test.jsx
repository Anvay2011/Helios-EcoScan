import { render, screen, fireEvent } from '@testing-library/react';
import axios from 'axios';
import App from './App';

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

beforeEach(() => {
  localStorage.clear();
  axios.get.mockImplementation((url) => Promise.resolve({
    data: url.endsWith('/get-reminders')
      ? { reminders: [] }
      : url.endsWith('/weather/')
        ? { description: 'clear', icon: '', temperature: 25, moisture: null, recommendation: 'No soil sensor connected' }
        : { error: 'Failed to fetch weather data' },
  }));
});

test('opens on the scan screen and says when there is no soil sensor', async () => {
  render(<App />);
  expect(screen.getByText(/Upload or Capture Plant Image/)).toBeInTheDocument();
  expect(await screen.findByText('No sensor')).toBeInTheDocument();
});

test('shows saved scans as text, never as HTML', async () => {
  localStorage.setItem('ecoScanHistory', JSON.stringify([
    { date: 'today', feature: 'plant', result: 'Name: Basil<br><img src=x alt="bad">' },
  ]));
  render(<App />);
  await screen.findByText('No sensor');
  fireEvent.click(screen.getByText(/History/));
  expect(screen.getByText(/Name: Basil/)).toBeInTheDocument();
  expect(screen.queryByAltText('bad')).toBeNull();
});

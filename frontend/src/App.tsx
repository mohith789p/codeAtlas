import { useState } from 'react';
import UrlInterface from './components/UrlInterface';
import ChatInterface from './components/ChatInterface';

export function App() {
  const [repo, setRepo] = useState<{ url: string; branch: string } | null>(null);

  if (!repo) {
    return (
      <UrlInterface
        onIndexed={(result) =>
          setRepo({
            url: result.repository.info.normalized_url,
            branch: result.repository.extraction.commit_ref || 'HEAD',
          })
        }
      />
    );
  }

  return (
    <ChatInterface
      key={repo.url}
      repoUrl={repo.url}
      branch={repo.branch}
      onBack={() => setRepo(null)}
    />
  );
}

export default App;

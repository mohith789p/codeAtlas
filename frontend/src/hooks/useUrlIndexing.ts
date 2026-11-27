import React, { useState } from 'react';
import { indexRepository, type IndexRepositoryResponse } from '../api/indexing';
import { validateGithubUrl } from '../utils/validateUrl';

export function useUrlIndexing(onIndexed?: (result: IndexRepositoryResponse) => void) {
  const [url, setUrl] = useState('');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setUrl(e.target.value);
    if (errorMessage) {
      setErrorMessage(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (isSubmitting) return;

    const result = validateGithubUrl(url);
    if (!result.isValid || !result.normalizedUrl) {
      setErrorMessage(result.error || 'Invalid GitHub repository URL.');
      return;
    }

    setErrorMessage(null);
    setIsSubmitting(true);

    try {
      const response = await indexRepository({ url: result.normalizedUrl });
      onIndexed?.(response);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Failed to index repository.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return {
    url,
    errorMessage,
    isSubmitting,
    handleInputChange,
    handleSubmit,
  };
}

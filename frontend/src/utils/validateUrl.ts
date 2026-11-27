export interface ValidationResult {
  isValid: boolean;
  error?: string;
  normalizedUrl?: string;
}

/**
 * Validates and normalizes GitHub repository URLs.
 * Successful inputs are normalized and returned without rejection.
 */

export function validateGithubUrl(rawInput: string): ValidationResult {
  const trimmed = rawInput.trim();

  // Case 1: Empty or whitespace-only input
  if (!trimmed) {
    return { isValid: false, error: 'Please enter a GitHub repository URL.' };
  }

  // Preparation: Automatically prefix https:// if no protocol scheme exists
  let urlStringToParse = trimmed;
  const hasScheme = /^[a-zA-Z][a-zA-Z\d+\-.]*:\/\//.test(trimmed);
  if (!hasScheme) {
    urlStringToParse = `https://${trimmed}`;
  }

  // Case 2: Malformed URL syntax
  let parsedUrl: URL;
  try {
    parsedUrl = new URL(urlStringToParse);
  } catch {
    return { isValid: false, error: 'Invalid URL syntax.' };
  }

  // Case 3: Unsupported protocol (must be http or https)
  if (parsedUrl.protocol !== 'http:' && parsedUrl.protocol !== 'https:') {
    return { isValid: false, error: 'Only HTTP and HTTPS protocols are supported.' };
  }

  const hostname = parsedUrl.hostname.toLowerCase();

  // Case 4: Non-GitHub domain
  if (!hostname.includes('github.com')) {
    return { isValid: false, error: 'Only GitHub repositories are supported.' };
  }

  // Case 5: Spoofed or incorrect domain (must strictly be github.com or www.github.com)
  if (hostname !== 'github.com' && hostname !== 'www.github.com') {
    return { isValid: false, error: 'Domain must strictly be github.com.' };
  }

  // Extract path segments (ignoring empty segments from multiple or trailing slashes)
  const pathSegments = parsedUrl.pathname
    .split('/')
    .filter((segment) => segment.length > 0);

  // Case 6: GitHub homepage (no path segments provided)
  if (pathSegments.length === 0) {
    return { isValid: false, error: 'Please enter a repository URL, not the GitHub homepage.' };
  }

  const [owner, rawRepo] = pathSegments;

  // Case 7: Missing username or repository name
  if (!owner || !rawRepo) {
    return { isValid: false, error: 'Please provide both username and repository name (e.g., github.com/user/repo).' };
  }

  // Normalize: Clean trailing .git if present
  const repo = rawRepo.replace(/\.git$/i, '');

  // Normalized repository URL (subpages, query parameters, and fragments are cleanly ignored)
  const normalizedUrl = `https://github.com/${owner}/${repo}`;

  return {
    isValid: true,
    normalizedUrl,
  };
}

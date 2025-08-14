# Universal Code Standards Guide

**Purpose:** Establish consistent, modern, professional coding standards for clean, maintainable code optimized for AI-assisted development across all programming languages.

## Core Principles

### 1. Modularity & Clean Architecture
- **Single Responsibility:** Each function/class/module does one thing well
- **Loose Coupling:** Minimal dependencies between components
- **High Cohesion:** Related functionality grouped together
- **Dependency Injection:** Pass dependencies rather than hardcode them

### 2. File Organization Standards
- **250 Line Maximum:** No file exceeds 250 lines (forces good modularity)
- **Descriptive Naming:** File names clearly indicate purpose and scope
- **Logical Grouping:** Related functionality in same file, separate concerns in different files
- **Folder Structure (adapt to language conventions):**
  ```
  /core/         - Business logic and domain operations
  /services/     - External integrations and I/O operations
  /utils/        - Reusable helper functions
  /interfaces/   - API definitions and contracts
  /config/       - Configuration and constant values
  /shared/       - Cross-cutting concerns
  ```

### 3. Path Management Standards
- **Centralized Path Configuration:** Never hardcode paths throughout the application
- **Single Source of Truth:** All path calculations must originate from centralized configuration
- **Path Abstraction:** Use descriptive function names or constants instead of raw paths
- **Future-Proof Structure:** Path changes should require updates in only one location
- **Environment Awareness:** Support different paths for development/staging/production

### 4. Centralized Logging & Error Management
- **Centralized Logging:** All logging must go through a central logging system
- **No Direct Output:** Avoid language-specific print/console statements in production code
- **Centralized Error Handling:** All error processing through dedicated error handler modules
- **Structured Output:** Use categorized loggers with consistent formatting and context
- **Environment Control:** Logging systems must support environment-based toggling
- **Implementation Patterns:**
  ```
  // Centralized logging (adapt syntax to your language)
  logger = get_logger("component_name")
  logger.info("Operation completed", {context: data})
  logger.error("Operation failed", {error: error_details})
  
  // Centralized error handling
  try {
    risky_operation()
  } catch (error) {
    standard_error = create_error("OPERATION_FAILED", "User message", context, error)
    handle_error(standard_error, "ComponentName")
  }
  
  // Environment-aware logging
  if (is_logging_enabled()) {
    log_debug("Debug information", context)
  }
  ```

## Function Design Standards

### Modern Professional Patterns

**1. Functional Programming (When Language Supports)**
```
// Clean, testable, reusable approach
process_user_data(user_data, config) {
  return validate_input(user_data)
    .then(data => transform_data(data, config))
    .then(result => format_output(result))
}
```

**2. Pure Functions When Possible**
```
// Predictable, testable
calculate_discount(price, discount_rate) {
  return price * (1 - discount_rate)
}
```

**3. Consistent Async Patterns**
```
// Standard pattern for async operations (adapt to language)
async fetch_user_profile(user_id) {
  try {
    response = await api_client.get("/users/" + user_id)
    return {success: true, data: response.data}
  } catch (error) {
    return handle_standard_error(error, "fetch_user_profile")
  }
}
```

## Naming Conventions (Language-Specific)

### Follow Language Conventions
- **JavaScript/Java:** camelCase for functions/variables, PascalCase for classes
- **Python/Ruby:** snake_case for functions/variables, PascalCase for classes
- **Go:** camelCase with public/private capitalization rules
- **Rust:** snake_case for functions/variables, PascalCase for types
- **C#:** PascalCase for public members, camelCase for private

### Universal Principles
- **Functions:** Action-oriented, clear intent (validate_emai, process_payment, render_profile)
- **Variables:** Descriptive nouns, no abbreviations unless universally understood
- **Constants:** Language-appropriate constant naming (SCREAMING_SNAKE_CASE or similar)
- **Files:** Language-appropriate descriptive naming (kebab-case, snake_case, or PascalCase)

### Examples (Multi-Language)
```python
# Python
def validate_email_address(email_string):
    user_profile_data = get_user_data()
    API_ENDPOINTS = {"user_profile": "/api/users"}

# JavaScript  
function validateEmailAddress(emailString) {
    const userProfileData = getUserData();
    const API_ENDPOINTS = {USER_PROFILE: "/api/users"};

# Go
func ValidateEmailAddress(emailString string) {
    userProfileData := getUserData()
    const API_ENDPOINTS = map[string]string{"userProfile": "/api/users"}
```

## Error Handling Standards

### Standardized Error Response Format
```
// Universal error structure (adapt syntax to language)
create_standard_error(type, message, context = {}, original_error = null) {
  return {
    success: false,
    error: {
      type: type,           // "VALIDATION_ERROR", "NETWORK_ERROR", "AUTH_ERROR"
      message: message,     // User-friendly message
      context: context,     // Relevant data for debugging
      timestamp: current_timestamp(),
      original_error: original_error?.message || null
    }
  }
}
```

### Consistent Error Handling Pattern
```
// Universal pattern (adapt to language error handling)
function process_user_action(action_data) {
  try {
    // Validate inputs
    validation = validate_action_data(action_data)
    if (!validation.is_valid) {
      return create_standard_error("VALIDATION_ERROR", validation.message, {action_data})
    }
    
    // Process action
    result = perform_action(action_data)
    return {success: true, data: result}
    
  } catch (error) {
    // Use centralized error handling and logging
    standard_error = create_standard_error("PROCESSING_ERROR", "Action could not be completed", {action_data}, error)
    
    // Log through centralized system
    logger.error("process_user_action failed", {error: error.message, action_data})
    
    return standard_error
  }
}
```

## Documentation Standards (AI-Optimized)

### Function Documentation
Use language-appropriate documentation syntax:

```python
# Python
def update_user_email(email: str, user_profile: dict) -> dict:
    """
    Validates user email and updates profile
    
    Args:
        email: User email address
        user_profile: Current user profile data
        
    Returns:
        dict: Result with success/error structure
    """
```

```javascript
// JavaScript
/**
 * Validates user email and updates profile
 * @param {string} email - User email address
 * @param {Object} userProfile - Current user profile data
 * @returns {Promise<Object>} Result with success/error structure
 */
const updateUserEmail = async (email, userProfile) => {
```

```go
// Go
// UpdateUserEmail validates user email and updates profile.
// It returns a result with success/error structure.
func UpdateUserEmail(email string, userProfile map[string]interface{}) map[string]interface{} {
```

### Inline Comments (Minimal, Strategic)
```
// Universal pattern - explain WHY, not WHAT
function process_payment(payment_data) {
  // Validate payment data before processing (security requirement)
  validation = validate_payment_data(payment_data)
  
  // Use configured payment gateway (from environment settings)
  gateway = get_payment_gateway()
  
  // Process with timeout for payment operations (PCI compliance)
  result = gateway.process(payment_data, {timeout: 30000})
  
  return result
}
```

## Reusability Standards

### Check Existing Resources First
```
// 1. Check for existing functions in current codebase
existing_validator = find_existing_function("validate_email")

// 2. Reuse existing configurations
api_config = get_global_config("api") || default_api_config

// 3. Extend existing utilities rather than duplicate
enhanced_validator(input) {
  return existing_validator(input) && additional_validation(input)
}
```

### Global State Usage Rules
- **Use existing globals when clean and logical** (language-dependent)
- **Avoid creating new globals unnecessarily**
- **Prefer dependency injection over global access**

### Function Composition Over Duplication
```
// Combine existing functions for new functionality
validate_and_process_user(user_data) {
  return validate_user_data(user_data)
    .then(process_user_registration)
    .then(send_welcome_email)
}
```

## Testing & Debugging (AI-Friendly)

### Testable Function Design
```
// Functions should be easily testable
testable_function(input) {
  log_debug("Input:", input)
  result = process_input(input)
  log_debug("Result:", result)
  return result
}
```

### Debugging Integration
```
// Environment-aware debugging
DEBUG_MODE = get_environment_flag("debug")

debug_log(message, data = null) {
  if (DEBUG_MODE) {
    logger.debug(message, data)
  }
}
```

## AI Development Optimization

### Clear Function Signatures
```
// AI can easily understand and extend (adapt to language typing)
authenticate_user({email, password, remember_me = false}) {
  // Clear inputs and outputs with type hints where supported
}
```

### Descriptive Return Objects
```
// AI can easily work with structured returns
return {
  success: true,
  data: {
    user_id: user.id,
    session_token: token,
    expires_at: expiration_date
  },
  meta: {
    login_method: "email",
    timestamp: current_timestamp()
  }
}
```

### Self-Documenting Code
```
// Code should read like well-written prose
should_allow_user_access(user, resource) {
  has_valid_subscription = check_subscription_status(user)
  has_resource_permission = check_resource_permission(user, resource)
  is_within_access_hours = check_access_hours()
  
  return has_valid_subscription && has_resource_permission && is_within_access_hours
}
```

## Performance & Production Standards

### Language-Appropriate Modern Features
- **Use modern language syntax** for cleaner code
- **Leverage language-specific performance patterns**
- **Follow language idioms and best practices**

### Resource Management
```
// Clean up resources appropriately for language
cleanup() {
  if (timer) clear_timer(timer)
  if (connection) close_connection(connection)
  if (file_handle) close_file(file_handle)
}
```

## Quality Checklist

Before committing any code, verify:

- [ ] File is under 250 lines
- [ ] Functions have single responsibility
- [ ] Naming follows language conventions
- [ ] Error handling uses standard format
- [ ] Reuses existing functions/variables where appropriate
- [ ] Has minimal, strategic comments
- [ ] Returns structured objects for complex operations
- [ ] Avoids global state pollution
- [ ] Testable and debuggable
- [ ] Follows language-specific async patterns consistently
- [ ] **Paths are centralized and never hardcoded**
- [ ] **Uses path abstraction functions or configuration**
- [ ] **Path changes require updates in only one location**
- [ ] **All logging uses centralized logging system**
- [ ] **All errors processed through centralized error handlers**
- [ ] **Logging supports environment-based control**
- [ ] **Uses appropriate categorized loggers**
- [ ] **Logging implementations respect environment flags**

## Language-Specific Adaptations

When applying these standards:

1. **Adapt naming conventions** to language norms
2. **Use language-appropriate** error handling mechanisms
3. **Follow language-specific** documentation syntax
4. **Leverage language features** (type systems, async patterns, etc.)
5. **Respect language idioms** and community standards
6. **Use language-appropriate** testing frameworks and patterns

## Example Implementation Framework

```
// Structure template (adapt syntax to your language)

// 1. Imports/Dependencies
import_required_modules()

// 2. Constants/Configuration
CONFIGURATION_VALUES = load_config()

// 3. Error Types
ERROR_TYPES = define_error_constants()

// 4. Main Function with Documentation
function main_function(parameters) {
  // Input validation
  // Main logic
  // Error handling
  // Return structured result
}

// 5. Helper Functions
function helper_function() {
  // Single responsibility
  // Clear naming
  // Proper error handling
}

// 6. Export/Expose for Testing
expose_for_testing({main_function, helper_function})
```

This guide establishes professional, modern standards optimized for AI-assisted development while remaining applicable across programming languages and maintaining clean, maintainable code quality.l
